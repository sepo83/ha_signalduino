"""Package context for SignalDuino's unittest suite."""

from pathlib import Path
import sys
from types import ModuleType


_CUSTOM_COMPONENTS = Path(__file__).resolve().parents[2]
if str(_CUSTOM_COMPONENTS) not in sys.path:
    sys.path.insert(0, str(_CUSTOM_COMPONENTS))

_PACKAGE_DIR = Path(__file__).resolve().parents[1]
_package = ModuleType("ha_signalduino")
_package.__path__ = [str(_PACKAGE_DIR)]
sys.modules.setdefault("ha_signalduino", _package)
