import shutil
import sys

import pytest
from conftest import DEPLOY, ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import release  # noqa: E402

NEW = release.Release("sha256:" + "a" * 64, "abc1234")
NEWER = release.Release("sha256:" + "b" * 64, "def5678")
EMPTY = release.Release(release.UNSET, "none")


@pytest.fixture
def root(tmp_path):
    copy = tmp_path / "deploy"
    shutil.copytree(DEPLOY, copy)
    for environment in release.ENVIRONMENTS:
        release.write(copy, environment, EMPTY)
    return copy


def test_a_release_moves_one_step_at_a_time(root):
    release.write(root, "dev", NEW)
    release.promote(root, "staging")
    assert release.read(root, "staging") == NEW
    assert release.read(root, "prod") == EMPTY


def test_prod_gets_what_staging_tested_not_what_dev_runs_now(root):
    release.write(root, "dev", NEWER)
    release.write(root, "staging", NEW)
    assert release.promote(root, "prod") == NEW


def test_prod_cannot_be_promoted_before_staging(root):
    release.write(root, "dev", NEW)
    with pytest.raises(release.ReleaseError, match="staging has no release"):
        release.promote(root, "prod")


def test_repeating_a_promotion_is_an_error(root):
    release.write(root, "dev", NEW)
    release.promote(root, "staging")
    with pytest.raises(release.ReleaseError, match="already runs"):
        release.promote(root, "staging")


def test_hand_edited_files_are_refused(root):
    path = root / "dev" / "release.yaml"
    path.write_text(path.read_text() + "replicas: 9\n")
    with pytest.raises(release.ReleaseError, match="edited by hand"):
        release.promote(root, "staging")


@pytest.mark.parametrize("digest", ["latest", "sha256:abc", "sha256:" + "a" * 64 + '"\nx: 1'])
def test_bad_digests_are_refused(root, digest):
    arguments = ["--root", str(root), "set", "dev", "--digest", digest, "--revision", "abc1234"]
    assert release.main(arguments) == 1
    assert release.read(root, "dev") == EMPTY
