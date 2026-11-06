export type Role = "member" | "servant" | "office" | "priest";

export type Me = {
  id: string;
  email: string | null;
  username: string | null;
  role: Role;
  is_publisher: boolean;
  status: string;
  church: string;
};

export type Named = { name_ar: string; name_en: string };

export type MyRecord = Named & {
  id: string;
  date_of_birth: string | null;
  gender: string;
  phone: string;
  email: string | null;
  address: string;
  family: string | null;
  status: string;
};

export type Relative = Named & {
  id: string;
  phone: string;
  email: string | null;
  address: string;
};

export type MySacrament = {
  id: string;
  person: string;
  kind: string;
  date: string;
  place: string;
  spouse_name: string;
};

export type Proposal = { kind: string; date: string; place: string; spouse_name?: string };

export type ChangeRequest = {
  id: string;
  person: string;
  person_name: string;
  sacrament: string | null;
  current: Proposal | null;
  proposed: Proposal;
  status: string;
  created_at: string;
  reviewed_at: string | null;
};

export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type PersonRow = Named & { id: string; status: string; family: string | null };

export type Person = PersonRow & {
  date_of_birth: string | null;
  gender: string;
  phone: string;
  email: string | null;
  address: string;
  has_account: boolean;
};

export type Family = { id: string; name: string };

export type FamilyDetail = Family & { members: PersonRow[] };

export type Sacrament = {
  id: string;
  person: string;
  person_name: string;
  kind: string;
  date: string;
  place: string;
  spouse: string | null;
  spouse_name: string;
  spouse_display_name: string;
};

export type VoucherOption = Named & { id: string };

export type Consent = { version: number; text_ar: string; text_en: string };

export type PublicForm = { church: string; open: boolean; consent: Consent | null };

export type MyRequest = Named & {
  status: string;
  date_of_birth: string | null;
  gender: string;
  phone: string;
  email: string | null;
  address: string;
  created_at: string;
  expires_at: string;
};

export type VouchingRow = Named & {
  id: string;
  date_of_birth: string;
  phone: string;
  expires_at: string;
};

export type JoinRow = Named & {
  id: string;
  status: string;
  assisted: boolean;
  voucher: string;
  voucher_name: string;
  expires_at: string;
};

export type JoinDetail = JoinRow & {
  date_of_birth: string | null;
  gender: string;
  phone: string;
  email: string | null;
  address: string;
  possible_duplicates: PersonRow[];
};

export type Invitation = Named & { church: string; email: string; consent: Consent | null };
