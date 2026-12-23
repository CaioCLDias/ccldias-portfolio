from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.content import ProjectKind
from app.models import Profile, Project
from app.repositories.media import SqlAlchemyMediaRepository, SqlAlchemyMediaUsage
from app.services.media import NormalizedImage

IMAGE = NormalizedImage(data=b"webp-bytes", width=800, height=600)
URL = "https://cdn.example.test/images/abc.webp"


def test_add_find_list_and_remove(db: Session) -> None:
    repo = SqlAlchemyMediaRepository(db)

    added = repo.add("images/abc.webp", URL, IMAGE)

    assert repo.find_by_key("images/abc.webp") == added
    assert repo.get(added.id) == added
    assert [r.id for r in repo.list_recent()] == [added.id]
    assert added.size_bytes == len(IMAGE.data)
    repo.remove(added.id)
    assert repo.get(added.id) is None


def test_usage_sees_the_profile_avatar_and_project_images(db: Session) -> None:
    usage = SqlAlchemyMediaUsage(db)
    assert not usage.is_used(URL)

    db.add(Profile(full_name="Caio Dias", email="contact@example.com", avatar_url=URL))
    db.flush()
    assert usage.is_used(URL)

    about = "https://cdn.example.test/images/about.webp"
    profile = db.scalars(select(Profile)).one()
    profile.about_image_url = about
    db.flush()
    assert usage.is_used(about)

    other = "https://cdn.example.test/images/other.webp"
    db.add(Project(slug="olla", name="Olla", kind=ProjectKind.PERSONAL, image_url=other))
    db.flush()
    assert usage.is_used(other)
