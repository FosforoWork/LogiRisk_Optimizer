import importlib.util
from pathlib import Path
import sys

import pytest

PATH = Path(__file__).resolve().parents[1] / 'scripts/validar_cifras.py'
spec = importlib.util.spec_from_file_location('validar_cifras', PATH)
cifras = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = cifras
spec.loader.exec_module(cifras)


def test_referencias_oro(capsys):
    if not cifras.ORO.is_file():
        pytest.skip(f'Oro ausente: se requiere {cifras.ORO} con SHA-256 {cifras.SHA256}')
    resultados = cifras.recalcular()
    assert len(resultados) == 24
    assert all(c.ok for c in resultados), [(c.nombre, c.esperado, c.obtenido) for c in resultados if not c.ok]
    assert cifras.main([]) == 0
    assert 'FALLA' not in capsys.readouterr().out.splitlines()[-1]


def test_rechaza_ausente_y_hash_distinto(tmp_path, capsys):
    path = tmp_path / 'data.csv'
    assert cifras.main(['--csv', str(path)]) == 1
    mensaje = capsys.readouterr().err
    assert 'Oro ausente' in mensaje and 'copia archivada' in mensaje and 'sha256sum' in mensaje
    path.write_bytes(b'otro snapshot')
    assert cifras.main(['--csv', str(path)]) == 1
    mensaje = capsys.readouterr().err
    assert 'SHA-256 no coincide' in mensaje and 'master es mutable' in mensaje


def test_cifra_discrepante():
    assert not cifras.Cifra('conteo', 1, 2, 'plan.md §2').ok
    assert cifras.Cifra('duración', .5, .531, 'plan.md §3', 1).ok
