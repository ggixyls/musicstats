"""Seed ONLY a reserved synthetic benchmark account; never real accounts."""
import json
import os

from sqlalchemy import delete, insert, select

from app.database import SessionLocal
from app.models import Artist, Genre, Listening, Track, User


def main():
    with SessionLocal.begin() as db:
        user = db.scalar(select(User).where(User.username == "__musicstats_load__"))
        if user is None:
            user = User(username="__musicstats_load__")
            db.add(user)
            db.flush()
        artist = db.scalar(select(Artist).where(Artist.name == "__load_artist__"))
        if artist is None:
            artist = Artist(name="__load_artist__")
            db.add(artist)
            db.flush()
        genre = db.scalar(select(Genre).where(Genre.name == "benchmark"))
        if genre is None:
            genre = Genre(name="benchmark")
            db.add(genre)
            db.flush()
        track = db.scalar(select(Track).where(
            Track.title == "__load_track__", Track.artist_id == artist.id
        ))
        if track is None:
            track = Track(
                title="__load_track__", artist_id=artist.id,
                genre_id=genre.id, duration_seconds=180,
            )
            db.add(track)
            db.flush()
        # Benchmark data is reset at every run; never delete music of other users.
        db.execute(delete(Listening).where(Listening.user_id == user.id))
        rows = int(os.getenv("BENCHMARK_ROWS", "20000"))
        for start in range(0, rows, 1000):
            db.execute(insert(Listening), [
                {"user_id": user.id, "track_id": track.id}
                for _ in range(min(1000, rows - start))
            ])
        result = {"user_id": user.id, "track_id": track.id, "seed_rows": rows}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
