"""Recovered from master_drug_safety_finalization.py. No project I/O at import."""
import hashlib
import zipfile

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def protected_parts(path):

    with zipfile.ZipFile(path) as z:

        return {
            name: sha_bytes(z.read(name))
            for name in z.namelist()
            if (
                name.startswith("word/media/")
                or name.startswith("word/comments")
                or name.startswith("word/embeddings/")
                or name.startswith("customXml/")
                or name.startswith("word/footnotes")
                or name.startswith("word/endnotes")
            )
        }
