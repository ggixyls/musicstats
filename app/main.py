
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import cache
from app.database import Base, engine, get_db
from app.models import Artist, Genre, Listening, Track, User
from app.schemas import ListeningCreate, TrackCreate, UserCreate


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="MusicStats API",
    description="Сервис анализа музыкальных предпочтений",
    version="1.0.1",
    lifespan=lifespan,
)

Instrumentator().instrument(app).expose(app)


@app.get("/")
def home():
    return {"service": "MusicStats", "version": "1.0.1"}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except SQLAlchemyError:
        raise HTTPException(503, "Database unavailable")


@app.post("/users", status_code=201)
def create_user(
    data: UserCreate,
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(User).where(User.username == data.username)
    )

    if existing:
        raise HTTPException(409, "User already exists")

    user = User(username=data.username)
    db.add(user)
    db.commit()
    db.refresh(user)

    return {"id": user.id, "username": user.username}



@app.post("/tracks", status_code=201)
def create_track(
    data: TrackCreate,
    db: Session = Depends(get_db),
):
    artist = db.scalar(
        select(Artist).where(Artist.name == data.artist)
    )

    if artist is None:
        artist = Artist(name=data.artist)
        db.add(artist)
        db.flush()

    genre_name = data.genre.strip().lower()

    if not genre_name:
        raise HTTPException(422, "Genre cannot be empty")

    genre = db.scalar(
        select(Genre).where(Genre.name == genre_name)
    )

    if genre is None:
        genre = Genre(name=genre_name)
        db.add(genre)
        db.flush()

    track = Track(
        title=data.title,
        artist_id=artist.id,
        genre_id=genre.id,
        duration_seconds=data.duration_seconds,
    )

    db.add(track)
    db.commit()
    db.refresh(track)

    return {
        "id": track.id,
        "title": track.title,
        "artist": artist.name,
        "genre": genre.name,
    }



@app.get("/tracks")
def get_tracks(
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(
            Track.id,
            Track.title,
            Artist.name.label("artist"),
            Genre.name.label("genre"),
            Track.duration_seconds,
        )
        .join(Artist, Track.artist_id == Artist.id)
        .join(Genre, Track.genre_id == Genre.id)
        .order_by(Track.id)
        .limit(100)
    ).mappings().all()

    return [dict(row) for row in rows]


@app.get("/genres")
def get_genres(
    db: Session = Depends(get_db),
):
    genres = db.scalars(
        select(Genre).order_by(Genre.name)
    ).all()

    return [
        {"id": genre.id, "name": genre.name}
        for genre in genres
    ]


@app.get("/statistics/{user_id}/genres")
def genre_statistics(
    user_id: int,
    db: Session = Depends(get_db),
):
    if not db.get(User, user_id):
        raise HTTPException(404, "User not found")

    rows = db.execute(
        select(
            Genre.name.label("genre"),
            func.count(Listening.id).label("plays"),
            func.sum(Track.duration_seconds).label("seconds"),
        )
        .select_from(Listening)
        .join(Track, Listening.track_id == Track.id)
        .join(Genre, Track.genre_id == Genre.id)
        .where(Listening.user_id == user_id)
        .group_by(Genre.id, Genre.name)
        .order_by(func.count(Listening.id).desc())
    ).mappings().all()

    return [
        {
            "genre": row["genre"],
            "plays": row["plays"],
            "minutes": round(row["seconds"] / 60, 2),
        }
        for row in rows
    ]


@app.post("/listenings", status_code=201)
def create_listening(
    data: ListeningCreate,
    db: Session = Depends(get_db),
):
    if not db.get(User, data.user_id):
        raise HTTPException(404, "User not found")

    if not db.get(Track, data.track_id):
        raise HTTPException(404, "Track not found")

    listening = Listening(
        user_id=data.user_id,
        track_id=data.track_id,
    )

    db.add(listening)
    db.commit()
    db.refresh(listening)

    return {"id": listening.id, "status": "saved"}


@app.get("/statistics/{user_id}")
def statistics(
    user_id: int,
    use_cache: bool = True,
    db: Session = Depends(get_db),
):
    # All queries in this request must see the same PostgreSQL snapshot.
    db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    if not db.get(User, user_id):
        raise HTTPException(404, "User not found")

    # A committed listening insert changes the count; stale generations are
    # never reused. We intentionally cache only this read-only endpoint.
    cache_key = None
    if use_cache and cache.client is not None:
        version, last_id = db.execute(
            select(func.count(Listening.id), func.max(Listening.id))
            .where(Listening.user_id == user_id)
        ).one()
        cache_key = f"musicstats:statistics:v1:{user_id}:{version}:{last_id}"
        cached = cache.read(cache_key)
        if cached is not None:
            return cached

    count, seconds = db.execute(
        select(
            func.count(Listening.id),
            func.coalesce(func.sum(Track.duration_seconds), 0),
        )
        .join(Track, Listening.track_id == Track.id)
        .where(Listening.user_id == user_id)
    ).one()

    top_artists = db.execute(
        select(
            Artist.name,
            func.count(Listening.id).label("plays"),
        )
        .select_from(Listening)
        .join(Track, Listening.track_id == Track.id)
        .join(Artist, Track.artist_id == Artist.id)
        .where(Listening.user_id == user_id)
        .group_by(Artist.id, Artist.name)
        .order_by(func.count(Listening.id).desc(), Artist.name)
        .limit(5)
    ).mappings().all()

    result = {
        "user_id": user_id,
        "total_listenings": count,
        "total_minutes": round(seconds / 60, 2),
        "top_artists": [dict(row) for row in top_artists],
    }
    # Do not publish a result under an older version observed before the query.
    if cache_key is not None and count == version:
        cache.write(cache_key, result)
    return result
