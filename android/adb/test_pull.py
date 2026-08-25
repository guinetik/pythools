"""Tests for the resilient adb puller.

These cover the exact failure modes hit while recovering a phone with a dead
screen over an unstable USB link: CRLF-tainted inventory parsing, /sdcard ->
local path mapping, per-file timeout scaling, Windows trailing-dot/space
filename normalization, resumable skip-by-size, and the retry/self-heal loop.
"""
import pull


# --- parse_inventory --------------------------------------------------------

def test_parse_inventory_splits_size_and_path():
    files = pull.parse_inventory("123\t/sdcard/DCIM/a.jpg\n")
    assert files == [pull.DeviceFile("/sdcard/DCIM/a.jpg", 123)]


def test_parse_inventory_strips_carriage_returns():
    # adb shell output on Windows arrives with CRLF; a trailing \r once made
    # every local path lookup miss.
    files = pull.parse_inventory("10\t/sdcard/a\r\n20\t/sdcard/b\r\n")
    assert files == [pull.DeviceFile("/sdcard/a", 10),
                     pull.DeviceFile("/sdcard/b", 20)]


def test_parse_inventory_ignores_blank_lines():
    assert pull.parse_inventory("\n5\t/sdcard/x\n\n") == [pull.DeviceFile("/sdcard/x", 5)]


def test_parse_inventory_keeps_spaces_in_path():
    files = pull.parse_inventory("7\t/sdcard/WhatsApp Documents/Orçamento.pdf\n")
    assert files[0].path == "/sdcard/WhatsApp Documents/Orçamento.pdf"
    assert files[0].size == 7


# --- device_to_local --------------------------------------------------------

def test_device_to_local_maps_under_dest(tmp_path):
    p = pull.device_to_local("/sdcard/DCIM/a.jpg", tmp_path)
    assert p == tmp_path / "DCIM" / "a.jpg"


def test_device_to_local_handles_nested_spaces(tmp_path):
    p = pull.device_to_local("/sdcard/WhatsApp Documents/x.pdf", tmp_path)
    assert p == tmp_path / "WhatsApp Documents" / "x.pdf"


# --- timeout_for_size -------------------------------------------------------

def test_timeout_has_a_floor_for_tiny_files():
    assert pull.timeout_for_size(0) == pull.TIMEOUT_BASE


def test_timeout_grows_with_size():
    assert pull.timeout_for_size(300 * 1024 * 1024) > pull.timeout_for_size(1024)


def test_timeout_is_capped():
    assert pull.timeout_for_size(50 * 1024 * 1024 * 1024) == pull.TIMEOUT_CAP


# --- Windows filename normalization ----------------------------------------

def test_windows_normalizes_trailing_dot():
    # WhatsApp 'Sent' docs are named 'DOC-....' with a trailing dot; Windows
    # silently drops it on write.
    assert pull.windows_normalize("DOC-20250101-WA0001.") == "DOC-20250101-WA0001"


def test_windows_normalizes_trailing_space():
    assert pull.windows_normalize("report .pdf ") == "report .pdf"


def test_windows_leaves_normal_names_untouched():
    assert pull.windows_normalize("photo.jpg") == "photo.jpg"


def test_local_candidates_include_normalized(tmp_path):
    cands = pull.local_candidates("/sdcard/x/DOC.", tmp_path)
    assert tmp_path / "x" / "DOC." in cands
    assert tmp_path / "x" / "DOC" in cands


# --- needs_pull (resumable skip-by-size) -----------------------------------

def test_needs_pull_true_when_absent():
    df = pull.DeviceFile("/sdcard/a.jpg", 100)
    assert pull.needs_pull(df, [], size_of=lambda p: None) is True


def test_needs_pull_false_when_present_with_matching_size(tmp_path):
    df = pull.DeviceFile("/sdcard/a.jpg", 100)
    target = tmp_path / "a.jpg"
    assert pull.needs_pull(df, [target], size_of=lambda p: 100) is False


def test_needs_pull_true_when_size_differs(tmp_path):
    df = pull.DeviceFile("/sdcard/a.jpg", 100)
    target = tmp_path / "a.jpg"
    assert pull.needs_pull(df, [target], size_of=lambda p: 99) is True


def test_needs_pull_matches_windows_normalized_candidate(tmp_path):
    # exact name absent, dot-stripped name present with right size -> skip
    df = pull.DeviceFile("/sdcard/x/DOC.", 50)
    exact = tmp_path / "x" / "DOC."
    normalized = tmp_path / "x" / "DOC"
    sizes = {normalized: 50}
    assert pull.needs_pull(df, [exact, normalized], size_of=sizes.get) is False


# --- Puller retry / self-heal loop -----------------------------------------

class FakeClient:
    """Deterministic stand-in for adb, driven by a script of pull outcomes."""
    def __init__(self, pull_results, online=True):
        self.pull_results = list(pull_results)  # each: True=clean, False=hang, 'drop'=offline after
        self.online = online
        self.reconnects = 0
        self.restarts = 0
        self.pull_calls = 0

    def is_online(self):
        return self.online

    def reconnect(self):
        self.reconnects += 1
        self.online = True

    def restart(self):
        self.restarts += 1
        self.online = True

    def pull(self, remote, local_path, timeout):
        self.pull_calls += 1
        outcome = self.pull_results.pop(0) if self.pull_results else True
        if outcome == "drop":
            self.online = False
            return False
        if outcome is True:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(b"x" * remote_size_hint[remote])
            return True
        return False  # hang / clean-but-empty


remote_size_hint = {}


def test_pull_file_succeeds_first_try(tmp_path):
    remote_size_hint["/sdcard/a"] = 5
    client = FakeClient([True])
    p = pull.Puller(client, tmp_path)
    ok = p.pull_file(pull.DeviceFile("/sdcard/a", 5))
    assert ok is True
    assert client.pull_calls == 1


def test_pull_file_retries_then_succeeds(tmp_path):
    remote_size_hint["/sdcard/b"] = 5
    client = FakeClient([False, False, True])
    p = pull.Puller(client, tmp_path)
    ok = p.pull_file(pull.DeviceFile("/sdcard/b", 5))
    assert ok is True
    assert client.pull_calls == 3


def test_pull_file_self_heals_after_drop(tmp_path):
    remote_size_hint["/sdcard/c"] = 5
    client = FakeClient(["drop", True])
    p = pull.Puller(client, tmp_path)
    ok = p.pull_file(pull.DeviceFile("/sdcard/c", 5))
    assert ok is True
    assert client.reconnects + client.restarts >= 1


def test_pull_file_gives_up_after_max_attempts(tmp_path):
    remote_size_hint["/sdcard/d"] = 5
    client = FakeClient([False] * 10)
    p = pull.Puller(client, tmp_path, max_attempts=4)
    ok = p.pull_file(pull.DeviceFile("/sdcard/d", 5))
    assert ok is False
    assert client.pull_calls == 4


def test_pull_file_skips_when_already_present(tmp_path):
    remote_size_hint["/sdcard/e"] = 5
    (tmp_path).mkdir(exist_ok=True)
    target = tmp_path / "e"
    target.write_bytes(b"xxxxx")  # size 5 matches
    client = FakeClient([True])
    p = pull.Puller(client, tmp_path)
    ok = p.pull_file(pull.DeviceFile("/sdcard/e", 5))
    assert ok is True
    assert client.pull_calls == 0  # skipped, no pull attempted
