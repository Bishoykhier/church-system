"use client";

import { useSyncExternalStore } from "react";

const KEY = "bible-reading-place";

export type ReadingPlace = { translation: string; book: string; name: string; chapter: number };

/** The place stays on this device only, so the server never learns what someone reads. */
export function saveReadingPlace(place: ReadingPlace) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(place));
  } catch {
    // Private browsing can refuse storage. Reading still works without remembering the place.
  }
}

function read() {
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function useReadingPlace(): ReadingPlace | null {
  const saved = useSyncExternalStore(
    () => () => {},
    read,
    () => null,
  );
  if (!saved) return null;
  try {
    return JSON.parse(saved) as ReadingPlace;
  } catch {
    return null;
  }
}
