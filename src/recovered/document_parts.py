"""Recovered from master_final_clean_submission.py. No project I/O at import."""
from pathlib import PurePosixPath

def is_comment_part(name):

    filename = PurePosixPath(name).name.lower()

    return (
        name.startswith("word/")
        and (
            filename.startswith("comments")
            or filename == "people.xml"
            or filename == "people.xml.rels"
        )
    )
