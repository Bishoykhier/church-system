from django.db import transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.policy import Action
from audit import services as audit
from content.models import Post, ScheduleCancellation, ScheduleItem
from content.schedule import occurrence_row, occurs_on, upcoming
from content.serializers import (
    CancelSerializer,
    PostSerializer,
    PostWriteSerializer,
    ScheduleItemSerializer,
)
from register.views import ChurchRecordsMixin, Pagination, RuleBasedMixin


def _visible_posts(user):
    return Post.objects.for_church(user.church_id).filter(withdrawn_at__isnull=True)


def _changed_fields(instance, data):
    return [name for name, value in data.items() if getattr(instance, name, None) != value]


class PostListView(RuleBasedMixin, generics.ListCreateAPIView):
    read_action = Action.POST_READ
    write_action = Action.POST_PUBLISH
    serializer_class = PostSerializer
    pagination_class = Pagination
    parser_classes = [MultiPartParser, JSONParser]

    def get_queryset(self):
        return _visible_posts(self.request.user)

    def create(self, request, *args, **kwargs):
        writer = PostWriteSerializer(data=request.data)
        writer.is_valid(raise_exception=True)
        data = dict(writer.validated_data)
        data.pop("remove_photo", None)
        with transaction.atomic():
            post = Post.objects.create(
                church_id=request.user.church_id, published_by=request.user, **data
            )
            audit.record(request.user, "post.published", post, fields=data.keys())
        return Response(PostSerializer(post).data, status=status.HTTP_201_CREATED)


class PostDetailView(RuleBasedMixin, APIView):
    read_action = Action.POST_READ
    write_action = Action.POST_PUBLISH
    parser_classes = [MultiPartParser, JSONParser]

    def _post(self, pk):
        post = _visible_posts(self.request.user).filter(pk=pk).first()
        if post is None:
            raise NotFound
        return post

    def get(self, request, pk):
        return Response(PostSerializer(self._post(pk)).data)

    def patch(self, request, pk):
        post = self._post(pk)
        writer = PostWriteSerializer(post, data=request.data, partial=True)
        writer.is_valid(raise_exception=True)
        data = dict(writer.validated_data)
        remove = data.pop("remove_photo", False)
        new_photo = data.get("photo")
        old_photo = post.photo if (new_photo or remove) and post.photo else None
        fields = _changed_fields(post, data)
        with transaction.atomic():
            for name, value in data.items():
                setattr(post, name, value)
            if remove and not new_photo:
                post.photo = ""
                post.photo_description = ""
                post.photo_consent_confirmed = False
                fields.append("photo")
            post.save()
            audit.record(request.user, "post.changed", post, fields=set(fields))
        if old_photo:
            old_photo.storage.delete(old_photo.name)
        return Response(PostSerializer(post).data)


class PostWithdrawView(RuleBasedMixin, APIView):
    write_action = Action.POST_PUBLISH

    def post(self, request, pk):
        with transaction.atomic():
            post = (
                _visible_posts(request.user).select_for_update(of=("self",)).filter(pk=pk).first()
            )
            if post is None:
                raise NotFound
            photo = post.photo
            name = photo.name if photo else None
            storage = photo.storage
            post.withdrawn_at = timezone.now()
            post.withdrawn_by = request.user
            post.photo = ""
            post.photo_description = ""
            post.save()
            audit.record(request.user, "post.withdrawn", post)
        if name:
            storage.delete(name)
        return Response(status=status.HTTP_204_NO_CONTENT)


class PostPhotoView(RuleBasedMixin, APIView):
    """The only way to a photo: signed in, consented, same church, and the post still published."""

    read_action = Action.POST_READ

    def get(self, request, pk):
        post = _visible_posts(request.user).filter(pk=pk).first()
        if post is None or not post.photo:
            raise Http404
        try:
            file = post.photo.storage.open(post.photo.name, "rb")
        except FileNotFoundError as error:
            raise Http404 from error
        return FileResponse(file, content_type="image/jpeg")


class UpcomingView(RuleBasedMixin, APIView):
    read_action = Action.SCHEDULE_READ

    def get(self, request):
        return Response(
            [occurrence_row(day, item) for day, item in upcoming(request.user.church_id)]
        )


class ScheduleItemListView(ChurchRecordsMixin, generics.ListCreateAPIView):
    model = ScheduleItem
    read_action = Action.SCHEDULE_EDIT
    write_action = Action.SCHEDULE_EDIT
    serializer_class = ScheduleItemSerializer
    pagination_class = Pagination

    def get_queryset(self):
        return super().get_queryset().order_by("date", "start_time")

    def perform_create(self, serializer):
        with transaction.atomic():
            item = serializer.save(church_id=self.request.user.church_id)
            audit.record(
                self.request.user, "schedule.created", item, fields=serializer.validated_data.keys()
            )


class ScheduleItemDetailView(ChurchRecordsMixin, generics.RetrieveUpdateDestroyAPIView):
    model = ScheduleItem
    read_action = Action.SCHEDULE_EDIT
    write_action = Action.SCHEDULE_EDIT
    serializer_class = ScheduleItemSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def perform_update(self, serializer):
        fields = _changed_fields(serializer.instance, serializer.validated_data)
        with transaction.atomic():
            item = serializer.save()
            audit.record(self.request.user, "schedule.changed", item, fields=fields)

    def perform_destroy(self, instance):
        with transaction.atomic():
            audit.record(self.request.user, "schedule.removed", instance)
            instance.delete()


class ScheduleCancelView(ChurchRecordsMixin, generics.GenericAPIView):
    """Removes one date from a repeating entry, leaving the others in place."""

    model = ScheduleItem
    read_action = Action.SCHEDULE_EDIT
    write_action = Action.SCHEDULE_EDIT

    def post(self, request, pk):
        item = self.get_object()
        serializer = CancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        day = serializer.validated_data["date"]
        if not occurs_on(item, day):
            raise ValidationError({"date": _("This entry doesn't happen on that date.")})
        with transaction.atomic():
            ScheduleCancellation.objects.get_or_create(item=item, date=day)
            audit.record(
                request.user, "schedule.date_cancelled", item, detail={"date": day.isoformat()}
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
