import os
from qgis.core import QgsProject, QgsRasterLayer, QgsVectorLayer

from .downloader import Downloader


class LayerLoader:
    """Usa o Downloader para baixar arquivos e os carrega como camadas no QGIS."""

    def __init__(self, server_url_format: str, destination_folder: str):
        self.downloader = Downloader(server_url_format, destination_folder)

    def _nome_exibicao(self, file_name: str) -> str:
        return os.path.splitext(file_name)[0].replace("_", " ").title()

    def _adicionar_camada(self, path: str, name: str, is_raster: bool) -> bool:
        layer = QgsRasterLayer(path, name) if is_raster else QgsVectorLayer(path, name, "ogr")
        if not layer.isValid():
            return False
        QgsProject.instance().addMapLayer(layer)
        return True

    def download_raster_layer(self, file_name: str) -> bool:
        path = self.downloader.download_file(file_name)
        return self._adicionar_camada(path, self._nome_exibicao(file_name), is_raster=True)

    def download_vector_layer(self, file_name: str) -> bool:
        path = self.downloader.download_file(file_name)
        return self._adicionar_camada(path, self._nome_exibicao(file_name), is_raster=False)

    def download_multiple_vector_layers(self, directory_path: str) -> list:
        """Baixa cada arquivo listado em self.downloader.file_names para directory_path.
        OBS: o slide do professor lista este método duas vezes (provável erro de digitação
        dele — talvez um devesse ser 'download_multiple_raster_layers'). Vale confirmar."""
        self.downloader.destination_folder = directory_path
        nomes = getattr(self.downloader, "file_names", [])
        return [self.download_vector_layer(nome) for nome in nomes]
