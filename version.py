__version__ = "0.10.1"

# _build_info.py is written only by the build workflow for untagged builds; it is
# git-ignored and absent in source checkouts and tagged releases.
try:
    from _build_info import BUILD_LABEL
except ImportError:
    BUILD_LABEL = ""
BUILD_LABEL = str(BUILD_LABEL or "").strip()


def display_version(version=__version__, label=None):
    """Version for people to read: "0.9.1", or "0.9.1+dev.3ce3dc8" for an untagged build."""
    label = BUILD_LABEL if label is None else str(label).strip()
    return f"{version}+{label}" if label else version


__display_version__ = display_version()
