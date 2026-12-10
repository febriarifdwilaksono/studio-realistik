# CA_DATA-style: pasang folder data sementara SEBELUM modul aplikasi dimuat.
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="studio-test-")
os.environ["STUDIO_DATA"] = _tmp
os.environ["STUDIO_ENV_FILE"] = os.path.join(_tmp, ".env")
os.environ.pop("DASHBOARD_PIN", None)
os.environ["STUDIO_PENJAGA"] = "0"
