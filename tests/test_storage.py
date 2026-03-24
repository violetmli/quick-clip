"""Tests for storage.py"""

import pytest
import storage


@pytest.fixture(autouse=True)
def fresh_db(tmp_path):
    """Initialize a fresh in-memory-like DB for each test via a temp file."""
    db_path = str(tmp_path / "test_clips.db")
    storage.init_db(db_path)
    yield
    # Reset module-level connection so next test gets a clean state
    if storage._conn:
        storage._conn.close()
        storage._conn = None


# ---------------------------------------------------------------------------
# init_db
# ---------------------------------------------------------------------------

def test_init_db_creates_table(tmp_path):
    db_path = str(tmp_path / "init_test.db")
    storage.init_db(db_path)
    row = storage._conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='clips'"
    ).fetchone()
    assert row is not None, "clips table should exist after init_db"
    storage._conn.close()
    storage._conn = None


def test_init_db_wal_mode(tmp_path):
    db_path = str(tmp_path / "wal_test.db")
    storage.init_db(db_path)
    mode = storage._conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode == "wal"
    storage._conn.close()
    storage._conn = None


# ---------------------------------------------------------------------------
# save_clip
# ---------------------------------------------------------------------------

def test_save_clip_returns_id():
    clip_id = storage.save_clip("hello world")
    assert isinstance(clip_id, int)
    assert clip_id >= 1


def test_save_clip_increments_id():
    id1 = storage.save_clip("first")
    id2 = storage.save_clip("second")
    assert id2 > id1


def test_save_clip_persists_content():
    storage.save_clip("persistent content")
    clips = storage.get_clips()
    assert any(c["content"] == "persistent content" for c in clips)


def test_save_clip_empty_tags():
    clip_id = storage.save_clip("no tags yet")
    clip = storage.get_clip_by_id(clip_id)
    assert clip["tags"] == ""


# ---------------------------------------------------------------------------
# get_clips
# ---------------------------------------------------------------------------

def test_get_clips_returns_list():
    storage.save_clip("a")
    storage.save_clip("b")
    result = storage.get_clips()
    assert isinstance(result, list)
    assert len(result) == 2


def test_get_clips_order_newest_first():
    id1 = storage.save_clip("older")
    id2 = storage.save_clip("newer")
    clips = storage.get_clips()
    assert clips[0]["id"] == id2
    assert clips[1]["id"] == id1


def test_get_clips_limit():
    for i in range(5):
        storage.save_clip(f"clip {i}")
    clips = storage.get_clips(limit=3)
    assert len(clips) == 3


def test_get_clips_tag_filter():
    id1 = storage.save_clip("tagged")
    storage.add_tag(id1, "work")
    storage.save_clip("untagged")
    clips = storage.get_clips(tag="work")
    assert len(clips) == 1
    assert clips[0]["id"] == id1


def test_get_clips_tag_no_false_positive():
    """Tag 'work' must not match clips tagged 'homework'."""
    id1 = storage.save_clip("clip a")
    storage.add_tag(id1, "homework")
    clips = storage.get_clips(tag="work")
    assert len(clips) == 0


def test_get_clips_empty_db():
    assert storage.get_clips() == []


# ---------------------------------------------------------------------------
# get_clip_by_id
# ---------------------------------------------------------------------------

def test_get_clip_by_id_found():
    clip_id = storage.save_clip("find me")
    clip = storage.get_clip_by_id(clip_id)
    assert clip is not None
    assert clip["content"] == "find me"
    assert clip["id"] == clip_id


def test_get_clip_by_id_not_found():
    result = storage.get_clip_by_id(99999)
    assert result is None


def test_get_clip_by_id_returns_dict():
    clip_id = storage.save_clip("dict check")
    clip = storage.get_clip_by_id(clip_id)
    assert isinstance(clip, dict)
    assert "id" in clip
    assert "content" in clip
    assert "timestamp" in clip
    assert "tags" in clip


# ---------------------------------------------------------------------------
# delete_clip
# ---------------------------------------------------------------------------

def test_delete_clip_existing():
    clip_id = storage.save_clip("delete me")
    result = storage.delete_clip(clip_id)
    assert result is True
    assert storage.get_clip_by_id(clip_id) is None


def test_delete_clip_nonexistent():
    result = storage.delete_clip(99999)
    assert result is False


def test_delete_clip_does_not_affect_others():
    id1 = storage.save_clip("keep me")
    id2 = storage.save_clip("delete me")
    storage.delete_clip(id2)
    assert storage.get_clip_by_id(id1) is not None


# ---------------------------------------------------------------------------
# add_tag
# ---------------------------------------------------------------------------

def test_add_tag_returns_true_on_existing_clip():
    clip_id = storage.save_clip("tag target")
    result = storage.add_tag(clip_id, "work")
    assert result is True


def test_add_tag_returns_false_on_missing_clip():
    result = storage.add_tag(99999, "work")
    assert result is False


def test_add_tag_stores_comma_wrapped():
    clip_id = storage.save_clip("tag format")
    storage.add_tag(clip_id, "work")
    clip = storage.get_clip_by_id(clip_id)
    assert ",work," in clip["tags"]


def test_add_tag_multiple_tags():
    clip_id = storage.save_clip("multi tag")
    storage.add_tag(clip_id, "work")
    storage.add_tag(clip_id, "code")
    clip = storage.get_clip_by_id(clip_id)
    assert ",work," in clip["tags"]
    assert ",code," in clip["tags"]


def test_add_tag_idempotent():
    clip_id = storage.save_clip("idempotent tag")
    storage.add_tag(clip_id, "work")
    storage.add_tag(clip_id, "work")
    clip = storage.get_clip_by_id(clip_id)
    assert clip["tags"].count("work") == 1


def test_add_tag_normalizes_case():
    clip_id = storage.save_clip("case tag")
    storage.add_tag(clip_id, "Work")
    clips = storage.get_clips(tag="work")
    assert any(c["id"] == clip_id for c in clips)


def test_add_tag_rejects_comma_in_tag():
    clip_id = storage.save_clip("bad tag")
    with pytest.raises(ValueError):
        storage.add_tag(clip_id, "bad,tag")


# ---------------------------------------------------------------------------
# search_clips
# ---------------------------------------------------------------------------

def test_search_clips_finds_match():
    storage.save_clip("hello world")
    results = storage.search_clips("world")
    assert len(results) == 1
    assert results[0]["content"] == "hello world"


def test_search_clips_case_insensitive():
    storage.save_clip("Hello World")
    results = storage.search_clips("hello")
    assert len(results) == 1


def test_search_clips_no_match():
    storage.save_clip("something else")
    results = storage.search_clips("zzznomatch")
    assert results == []


def test_search_clips_multiple_matches():
    storage.save_clip("python is great")
    storage.save_clip("I love python")
    storage.save_clip("java is fine")
    results = storage.search_clips("python")
    assert len(results) == 2


def test_search_clips_returns_list_of_dicts():
    storage.save_clip("search me")
    results = storage.search_clips("search")
    assert isinstance(results, list)
    assert isinstance(results[0], dict)


# ---------------------------------------------------------------------------
# error handling
# ---------------------------------------------------------------------------

def test_operations_fail_without_init():
    # Temporarily unset the connection
    original = storage._conn
    storage._conn = None
    with pytest.raises(RuntimeError, match="init_db"):
        storage.save_clip("no db")
    storage._conn = original


# ---------------------------------------------------------------------------
# edge cases
# ---------------------------------------------------------------------------

def test_save_clip_empty_string():
    clip_id = storage.save_clip("")
    clip = storage.get_clip_by_id(clip_id)
    assert clip is not None
    assert clip["content"] == ""


def test_add_tag_strips_whitespace():
    clip_id = storage.save_clip("whitespace tag")
    storage.add_tag(clip_id, "  work  ")
    clips = storage.get_clips(tag="work")
    assert any(c["id"] == clip_id for c in clips)


def test_get_clips_tag_strips_whitespace():
    clip_id = storage.save_clip("tagged clip")
    storage.add_tag(clip_id, "python")
    clips = storage.get_clips(tag="  python  ")
    assert len(clips) == 1
    assert clips[0]["id"] == clip_id


def test_get_clips_tag_with_comma_raises():
    with pytest.raises(ValueError):
        storage.get_clips(tag="bad,tag")


def test_search_clips_empty_query_returns_all():
    storage.save_clip("alpha")
    storage.save_clip("beta")
    results = storage.search_clips("")
    assert len(results) == 2
