import os
import sys
import glob
import subprocess
import importlib
import ee 
import geemap

_LIBS_DIR = os.path.expanduser("~/.qgis_gee_libs")  # guarda o caminho de uma pasta onde vamos instalar o earthengine-api e o geemap


def _achar_python_real():
    """Acha o Python "de verdade" escondido dentro do pacote do QGIS.app (já que
    sys.executable aponta pro app do QGIS, não pra um interpretador Python usável).
    Se não achar nenhum, usa sys.executable mesmo, como último recurso."""
    py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    candidatos = glob.glob(
        os.path.join(os.path.dirname(sys.executable), "**", py_ver), recursive=True
    )
    return candidatos[0] if candidatos else sys.executable


def _garantir_dependencias():
    """Instala ee/geemap numa pasta fixa e a adiciona ao sys.path, evitando
    depender de onde o Python embutido do QGIS acha que fica o site-packages do usuário."""
    os.makedirs(_LIBS_DIR, exist_ok=True)  # cria a pasta de libs
    if _LIBS_DIR not in sys.path:
        sys.path.insert(0, _LIBS_DIR)
    importlib.invalidate_caches()

    faltando = []
    for pkg, modulo in [("earthengine-api", "ee"), ("geemap", "geemap")]:
        try:
            importlib.import_module(modulo)
        except ImportError:
            faltando.append(pkg)

    if faltando:
        python_real = _achar_python_real()  # acha o Python certo do QGIS
        print("Atualizando pip...")
        subprocess.run([python_real, "-m", "pip", "install", "--upgrade", "pip"], capture_output=True)

        print(f"Instalando dependências em {_LIBS_DIR} usando {python_real}: {faltando}...")
        subprocess.check_call([
            python_real, "-m", "pip", "install", "--upgrade",
            "--prefer-binary", "--only-binary=cryptography",
            "--target", _LIBS_DIR,
            "pandas<1.4",  # compatível com o numpy 1.20.x que já vem no QGIS
            *faltando,
        ])
        importlib.invalidate_caches()

    return importlib.import_module("ee"), importlib.import_module("geemap")


#ee, geemap = _garantir_dependencias()  # roda tudo isso já ao importar o arquivo


class Downloader:
    """Autentica no Google Earth Engine e baixa um arquivo raster da coleção configurada."""

    def __init__(self, server_url_format: str, destination_folder: str):
        self.server_url_format = server_url_format  # ID da ImageCollection no GEE
        self.destination_folder = destination_folder
        self.project_id = None
        self.start_date = None
        self.end_date = None
        self.bbox = None  # (xmin, ymin, xmax, ymax)

    def initialize(self, project_id: str):
        """Conecta com o Google Earth Engine usando o Project ID informado."""
        self.project_id = project_id
        try:
            ee.Initialize(project=project_id)
        except Exception:
            ee.Authenticate()
            ee.Initialize(project=project_id)

    def download_file(self, name: str) -> str:
        if not self.bbox or not self.start_date or not self.end_date:
            raise ValueError("Defina bbox, start_date e end_date antes de baixar.")

        os.makedirs(self.destination_folder, exist_ok=True)
        output_path = os.path.join(self.destination_folder, name)

        xmin, ymin, xmax, ymax = self.bbox
        aoi = ee.Geometry.BBox(xmin, ymin, xmax, ymax)

        # 1) abre a coleção pelo ID  2) filtra pelas datas  3) filtra pela área
        colecao = (
            ee.ImageCollection(self.server_url_format)
            .filterDate(self.start_date, self.end_date)
            .filterBounds(aoi)
        )
        # Pega a primeira imagem da coleção filtrada
        imagem = colecao.first()
        if imagem is None:
            raise ValueError("Nenhuma imagem encontrada para os filtros informados.")

        # Baixa a imagem de verdade do Google pro computador (scale=10 = resolução de 10 metros por pixel).
        geemap.ee_export_image(imagem, filename=output_path, scale=10, region=aoi)

        # Devolve o caminho do arquivo baixado, pro LayerLoader saber onde ele está.
        return output_path
