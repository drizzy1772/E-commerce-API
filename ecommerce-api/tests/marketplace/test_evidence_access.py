


import hashlib
from decimal import Decimal
import pytest
from app.marketplace.enums import EvidenceType, EvidenceVisibility, VersionStatus
from app.marketplace.models import PromptEvidence, PromptListing, PromptVersion
import pytest_asyncio

BASE = "/api/v1/seller"

async def seed(db, seller):

    listing = PromptListing(
        seller_id=seller.id,
        title="Test listing",
        public_description="Test description",
        price=Decimal("10.00")
    )

    db.add(listing)
    await db.commit()
    await db.refresh(listing)

    version = PromptVersion(
        listing_id=listing.id,
        version=1,
        prompt_text="secret",
        current_hash="a" * 64,
        status=VersionStatus.IN_REVIEW
    )

    db.add(version)
    await db.commit()
    await db.refresh(version)

    return version

async def add_evidence(db, version_id, visibility, tag):

    evidence = PromptEvidence(
        version_id=version_id,
        type=EvidenceType.SCREENSHOT,
        visibility=visibility,
        model_used="gpt-x",
        storage_key=tag + ".png",
        content_hash=hashlib.sha256(tag.encode("utf-8")).hexdigest(),
        prompt_hash="b" * 64
    )

    db.add(evidence)
    await db.commit()
    await db.refresh(evidence)
    return evidence

@pytest_asyncio.fixture
async def seeded(db_session, seller):
    version = await seed(db_session, seller)

    pub = await add_evidence(
        db=db_session,
        version_id=version.id,
        visibility=EvidenceVisibility.PUBLIC,
        tag="pub"
    )

    hid = await add_evidence(
        db=db_session,
        version_id=version.id,
        visibility=EvidenceVisibility.MODERATOR_ONLY,
        tag="hid"
    )

    return (version, pub, hid)

@pytest.mark.asyncio
async def test_owner_sees_all(client, seller, seeded, authenticate_as):
    version = seeded[0]

    authenticate_as(seller)

    response = client.get(f"{BASE}/versions/{version.id}/evidence")

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 2

@pytest.mark.asyncio
async def test_moderator_sees_all(client, moderator, seeded, authenticate_as):
    version = seeded[0]

    authenticate_as(moderator)

    response = client.get(f"{BASE}/versions/{version.id}/evidence")

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 2

@pytest.mark.asyncio
async def test_buyer_sees_only_public(client, buyer, seeded, authenticate_as):
    version = seeded[0]

    authenticate_as(buyer)

    response = client.get(f"{BASE}/versions/{version.id}/evidence")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["visibility"] == "public"
    assert "prompt_hash" not in data[0]

@pytest.mark.asyncio
async def test_guest_sees_only_public(client, seeded):
    version = seeded[0]

    response = client.get(f"{BASE}/versions/{version.id}/evidence")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["visibility"] == "public"


@pytest.mark.asyncio
async def test_hidden_file_404_same_as_missing(client, seeded, buyer, authenticate_as):
    version, _, hid = seeded
    authenticate_as(buyer)

    hidden = client.get(f"{BASE}/versions/{version.id}/evidence/{hid.id}/file")
    missing = client.get(f"{BASE}/versions/{version.id}/evidence/999999/file")

    assert hidden.status_code == 404
    assert missing.status_code == 404
    assert hidden.json() == missing.json()


@pytest.mark.asyncio
async def test_public_file_downloads(client, seeded, buyer, authenticate_as, tmp_path, monkeypatch):
    version, pub, _ = seeded

    monkeypatch.setattr("app.services.storage.UPLOAD_DIR", tmp_path)
    (tmp_path / "pub.png").write_bytes(b"PNGDATA")

    authenticate_as(buyer)

    response = client.get(f"{BASE}/versions/{version.id}/evidence/{pub.id}/file")

    assert response.status_code == 200
    assert response.content == b"PNGDATA"

@pytest.mark.asyncio
async def test_link_evidence_returns_400(client, db_session, seller, authenticate_as):
    version = await seed(db_session, seller)

    url = "https://example.com"
    
    link_ev = PromptEvidence(
        version_id=version.id,
        type=EvidenceType.LINK,
        visibility=EvidenceVisibility.PUBLIC,
        model_used="test-model",
        storage_key=None,
        prompt_hash=version.current_hash,
        url=url,
        content_hash=hashlib.sha256(url.encode()).hexdigest()
    )

    db_session.add(link_ev)
    await db_session.commit()

    authenticate_as(seller)

    response = client.get(f"{BASE}/versions/{version.id}/evidence/{link_ev.id}/file")

    assert response.status_code == 400

@pytest.mark.asyncio
async def test_missing_file_on_disk_returns_404(client, seeded, buyer, authenticate_as, tmp_path, monkeypatch):
    version, pub, _ = seeded

    monkeypatch.setattr("app.services.storage.UPLOAD_DIR", tmp_path)

    authenticate_as(buyer)

    response = client.get(f"{BASE}/versions/{version.id}/evidence/{pub.id}/file")

    assert response.status_code == 404

def test_path_traversal_is_blocked():
    from app.services.storage import get_evidence_file_path

    with pytest.raises(ValueError):
        get_evidence_file_path("../../etc/passwd")