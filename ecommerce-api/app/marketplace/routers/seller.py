


from fastapi.responses import FileResponse

from app.marketplace.services.seller_service import (
    get_visible_evidence,
    get_evidence_item,
)

from app.services.storage import get_evidence_file_path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.marketplace.schemas.seller import CreateListingRequest
from app.marketplace.services.seller_service import create_listing, add_evidence, submit_version
from app.dependencies.idempotency import get_current_user
from app.database import get_sync_db
from app.marketplace.enums import EvidenceType, EvidenceVisibility, VersionStatus

from typing import Optional

from fastapi import (
    APIRouter, Depends, HTTPException, status,
    Form, UploadFile, File
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.marketplace.schemas.seller import CreateListingRequest
from app.marketplace.schemas.version import CreateVersionRequest
from app.marketplace.services.seller_service import (
    create_listing,
    add_evidence,
    submit_version,
    create_version,
    get_visible_evidence,
    get_evidence_item,
)
from app.dependencies.idempotency import get_current_user
from app.database import get_sync_db
from app.marketplace.enums import EvidenceType, EvidenceVisibility, VersionStatus
from app.marketplace.models import PromptVersion, PromptListing
from app.services.storage import get_evidence_file_path
from app.services.auth_service import get_current_user_optional


from app.marketplace.schemas.version import CreateVersionRequest

router = APIRouter(prefix='/seller', tags=["Seller"])

@router.post("/listings", status_code=status.HTTP_201_CREATED)
def api_create_listing(
    request_data: CreateListingRequest,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'seller' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden"
        )

    created_listing = create_listing(db, current_user.id, request_data)
    
    return created_listing

@router.post("/versions/{version_id}/submit", status_code=status.HTTP_200_OK)
def api_submit_version(
    version_id: int,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'seller' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden"
        )

    try:
        version = submit_version(db, version_id, current_user.id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return version

@router.post("/versions/{version_id}/evidence", status_code=status.HTTP_201_CREATED)
def api_upload_evidence(
    version_id: int,
    evidence_type: str = Form(...),
    visibility: str = Form(...),
    ai_model: str = Form(..., alias="model_used"),
    url: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'seller' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden"
        )

    if file and url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either a file or a URL, not both."
        )

    stmt = (
        select(PromptVersion, PromptListing)
        .join(PromptListing, PromptVersion.listing_id == PromptListing.id)
        .where(PromptVersion.id == version_id)
    )

    result = db.execute(stmt).first()

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prompt version is not found"
        )


    version, listing = result

    if listing.seller_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this listing"
        )

    try:
        evidence_type_enum = EvidenceType(evidence_type)
        visibility_enum = EvidenceVisibility(visibility)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid evidence_type or visibility"
        )

    if evidence_type_enum == EvidenceType.LINK and url is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL is required for link evidence"
        )

    if evidence_type_enum in [EvidenceType.SCREENSHOT, EvidenceType.CHAT_LOG] and file is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is required for screenshot or chat_log evidence"
        )

    if version.status not in [VersionStatus.DRAFT, VersionStatus.CHANGES_REQUESTED]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evidence can only be uploaded for draft or changes_requested versions"
        )

    created_evidence = add_evidence(
        db=db,
        version=version,
        evidence_type=evidence_type_enum,
        visibility=visibility_enum,
        model_used=model_name,
        url=url,
        file=file
    )

    return created_evidence


@router.post("/listings/{listing_id}/versions", status_code=status.HTTP_201_CREATED)
def api_create_version(
    listing_id: int,
    request_data: CreateVersionRequest,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user)
):
    if 'seller' not in current_user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden"
        )
    
    try:
        version = create_version(db, listing_id, current_user.id, request_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return version


@router.get("/versions/{version_id}/evidence", status_code=status.HTTP_200_OK)
def api_evidence_versions(
    version_id: int,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user_optional)
):
    try:
        service = get_visible_evidence(db, version_id, current_user)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

    result = []

    for evidence in service:
        item = {
            "id": evidence.id,
            "version_id": evidence.version_id,
            "type": evidence.type,
            "visibility": evidence.visibility,
            "model_used": evidence.model_used,
            "url": evidence.url,
            "content_hash": evidence.content_hash,
            "caption": evidence.caption,
            "captured_at": evidence.captured_at,
            "created_at": evidence.created_at
        }
        result.append(item)
    
    return result




@router.get("/versions/{version_id}/evidence/{evidence_id}/file", status_code=status.HTTP_200_OK)
def api_download_evidence(
    version_id: int,
    evidence_id: int,
    db: Session = Depends(get_sync_db),
    current_user = Depends(get_current_user_optional)
):
    try:
        service = get_evidence_item(db, version_id, evidence_id, current_user)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )

    if service.type == EvidenceType.LINK:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Link evidence cannot be downloaded"
        )

    try:
        file_path = get_evidence_file_path(service.storage_key)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Evidence not found"
        )

    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence file not found"
        )

    return FileResponse(
        path=file_path,
        filename=file_path.name
    )

    

