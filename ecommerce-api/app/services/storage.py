


import shutil
from pathlib import Path
from fastapi import UploadFile, HTTPException, status


UPLOAD_DIR = Path("uploads/evidence")

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def save_evidence_file(file: UploadFile, storage_key: str) -> str:

    target_path = UPLOAD_DIR / storage_key

    with open(target_path, "wb") as dest_file:
        shutil.copyfileobj(file.file, dest_file)

    return storage_key

def get_evidence_file_path(storage_key: str) -> Path:

    upload_root = UPLOAD_DIR.resolve()
    file_path = (upload_root / storage_key).resolve()

    if not file_path.is_relative_to(upload_root):
        raise ValueError("Invalid evidence storage key")
    
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file not found on disk"
        )

    return file_path

def delete_evidence_file(storage_key: str) -> None:
    upload_root = UPLOAD_DIR.resolve()
    file_path = (upload_root / storage_key).resolve()

    if not file_path.is_relative_to(upload_root):
        raise ValueError("Invalid evidence storage key")

    if not file_path.exists():
        return

    if not file_path.is_file():
        raise ValueError("Invalid file path")

    file_path.unlink()