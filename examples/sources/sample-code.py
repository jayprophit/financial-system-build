__all__ = ["merge_notes", "NoteStore"]


def merge_notes(local, remote):
    """Merge two note versions by updated_at timestamp."""
    if local["updated_at"] >= remote["updated_at"]:
        return local
    return remote


class NoteStore:
    """Append-only local note store."""

    def __init__(self, path):
        self.path = path
        self.notes = {}

    def put(self, note):
        self.notes[note["id"]] = note
        return note["id"]

    def get(self, note_id):
        return self.notes.get(note_id)
