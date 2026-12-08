# -*- coding: utf-8 -*-
import os
import traceback

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QAction, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QRadioButton, QButtonGroup, QCheckBox, QFileDialog, QTreeWidget,
    QTreeWidgetItem, QMessageBox, QProgressBar, QLineEdit
)
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsProviderRegistry, QgsDataProvider,
    QgsVectorFileWriter, QgsCoordinateTransformContext
)

try:
    from osgeo import ogr
except Exception:
    ogr = None


class VectorEmptyChecker:
    """QGIS plugin entry point."""

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None
        self.items = []

    def initGui(self):
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        self.action = QAction(QIcon(icon_path), "EmptyVectorChecker", self.iface.mainWindow())
        self.action.triggered.connect(self.run)
        self.iface.addPluginToMenu("&EmptyVectorChecker", self.action)
        self.iface.addToolBarIcon(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginMenu("&EmptyVectorChecker", self.action)
            self.iface.removeToolBarIcon(self.action)

    def run(self):
        self.dialog = QDialog(self.iface.mainWindow())
        self.dialog.setWindowTitle("EmptyVectorChecker")
        self.dialog.resize(820, 560)
        layout = QVBoxLayout(self.dialog)

        layout.addWidget(QLabel(
            "Scan vector layers already loaded in the project or vector datasets that have not been opened."
        ))

        row = QHBoxLayout()
        self.scan_loaded = QCheckBox("Scan layers in current project")
        self.scan_loaded.setChecked(True)
        self.scan_disk = QCheckBox("Scan files/folders on disk")
        self.scan_disk.setChecked(True)
        row.addWidget(self.scan_loaded)
        row.addWidget(self.scan_disk)
        layout.addLayout(row)

        file_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(
            "GDB: select the .gdb folder | GPKG: select the .gpkg file | SHP: select the folder containing .shp files"
        )
        browse_gdb = QPushButton("Select GDB (.gdb)")
        browse_gpkg = QPushButton("Select GPKG (.gpkg)")
        browse_shp_folder = QPushButton("Select SHP Folder")
        browse_gdb.clicked.connect(self.choose_gdb)
        browse_gpkg.clicked.connect(self.choose_gpkg)
        browse_shp_folder.clicked.connect(self.choose_shp_folder)
        file_row.addWidget(self.path_edit)
        file_row.addWidget(browse_gdb)
        file_row.addWidget(browse_gpkg)
        file_row.addWidget(browse_shp_folder)
        layout.addLayout(file_row)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["Source / Layer", "Feature count", "Status", "Action"])
        self.tree.setAlternatingRowColors(True)
        layout.addWidget(self.tree)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)

        buttons = QHBoxLayout()
        scan_btn = QPushButton("Scan")
        scan_btn.clicked.connect(self.scan)
        buttons.addWidget(scan_btn)
        self.mark_radio = QRadioButton("Mark with _empty suffix")
        self.delete_radio = QRadioButton("Delete empty data")
        self.mark_radio.setChecked(True)
        group = QButtonGroup(self.dialog)
        group.addButton(self.mark_radio)
        group.addButton(self.delete_radio)
        buttons.addWidget(self.mark_radio)
        buttons.addWidget(self.delete_radio)
        buttons.addStretch(1)
        self.apply_btn = QPushButton("Apply to empty results")
        self.apply_btn.clicked.connect(self.apply_action)
        buttons.addWidget(self.apply_btn)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.dialog.close)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self.dialog.setLayout(layout)
        self.dialog.show()

    def choose_gdb(self):
        # A FileGDB is a directory dataset; select the .gdb directory itself.
        path = QFileDialog.getExistingDirectory(
            self.dialog, "Select File Geodatabase folder (.gdb)"
        )
        if path:
            if path.lower().endswith(".gdb"):
                self.path_edit.setText(path)
            else:
                QMessageBox.warning(
                    self.dialog, "Not a GDB folder",
                    "For a File Geodatabase, select the folder whose name ends with .gdb."
                )

    def choose_gpkg(self):
        path, _ = QFileDialog.getOpenFileName(
            self.dialog, "Select GeoPackage file", "",
            "GeoPackage (*.gpkg)"
        )
        if path:
            self.path_edit.setText(path)

    def choose_shp_folder(self):
        path = QFileDialog.getExistingDirectory(
            self.dialog, "Select folder containing Shapefiles"
        )
        if path:
            self.path_edit.setText(path)

    def _add_result(self, label, count, status, action, meta):
        item = QTreeWidgetItem([label, str(count), status, action])
        item.setData(0, Qt.UserRole, meta)
        self.tree.addTopLevelItem(item)
        self.items.append((item, meta, count))

    def scan(self):
        self.tree.clear()
        self.items = []
        targets = []
        if self.scan_loaded.isChecked():
            for layer in QgsProject.instance().mapLayers().values():
                if isinstance(layer, QgsVectorLayer) and layer.isValid():
                    try:
                        count = layer.featureCount()
                        meta = {"kind": "loaded", "layer_id": layer.id(),
                                "name": layer.name(), "source": layer.source()}
                        self._add_result("[Project] " + layer.name(), count,
                                         "EMPTY" if count == 0 else "Not empty",
                                         "Dapat diproses" if count == 0 else "-", meta)
                    except Exception as exc:
                        self._add_result("[Project] " + layer.name(), "-", "Failed",
                                         str(exc), {"kind": "error"})

        if self.scan_disk.isChecked():
            path = self.path_edit.text().strip()
            if path:
                if os.path.isfile(path):
                    if path.lower().endswith((".shp", ".gpkg")):
                        targets.append(path)
                    else:
                        QMessageBox.warning(
                            self.dialog, "Format tidak didukung",
                            "Select a .gpkg file or a folder containing Shapefiles or .gdb datasets."
                        )
                        return
                elif os.path.isdir(path):
                    # A selected .gdb directory is itself one dataset, not merely
                    # a parent folder to be traversed.
                    if path.lower().endswith(".gdb"):
                        targets.append(path)
                    else:
                        for base, dirs, names in os.walk(path):
                            dirs[:] = [d for d in dirs if not d.lower().endswith(".gdb") and not d.startswith(".")]
                            for name in names:
                                low = name.lower()
                                if low.endswith((".shp", ".gpkg")):
                                    targets.append(os.path.join(base, name))
                            # FileGDB is a directory dataset
                            for d in list(os.listdir(base)):
                                full = os.path.join(base, d)
                                if d.lower().endswith(".gdb") and os.path.isdir(full):
                                    targets.append(full)
                else:
                    QMessageBox.warning(self.dialog, "Path not found", "Select a valid file or folder.")
                    return
            elif self.scan_disk.isChecked():
                QMessageBox.information(self.dialog, "Select source", "Select a file or folder to scan, or disable the disk scan option.")
                return

            unique = []
            seen = set()
            for t in targets:
                if t not in seen:
                    seen.add(t); unique.append(t)
            for path in unique:
                self._scan_dataset(path)

        self.tree.resizeColumnToContents(0)
        self.tree.resizeColumnToContents(1)
        self.progress.setValue(100)

    def _scan_dataset(self, path):
        if ogr is None:
            self._add_result(path, "-", "Failed", "GDAL/OGR is not available", {"kind": "error"})
            return
        ds = None
        try:
            ds = ogr.Open(path, 0)
            if ds is None:
                return
            for i in range(ds.GetLayerCount()):
                lyr = ds.GetLayerByIndex(i)
                if lyr is None:
                    continue
                name = lyr.GetName()
                count = lyr.GetFeatureCount()
                meta = {"kind": "disk_layer", "path": path, "layer_name": name,
                        "driver": ds.GetDriver().GetName()}
                label = os.path.basename(path) + " :: " + name
                self._add_result(label, count, "EMPTY" if count == 0 else "Not empty",
                                 "Dapat diproses" if count == 0 else "-", meta)
        except Exception as exc:
            self._add_result(path, "-", "Failed", str(exc), {"kind": "error"})
        finally:
            ds = None

    def apply_action(self):
        empty = [(item, meta) for item, meta, count in self.items
                 if count == 0 and meta.get("kind") in ("loaded", "disk_layer")]
        if not empty:
            QMessageBox.information(self.dialog, "No empty data", "No layers with zero features were found.")
            return
        verb = "menghapus" if self.delete_radio.isChecked() else "menandai"
        reply = QMessageBox.question(
            self.dialog, "Confirmation",
            "Anda akan %s %d layer kosong. Tindakan ini dapat mengubah/menghapus data di disk.\\n\\nLanjutkan?"
            % (verb, len(empty)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        successes, failures = 0, []
        for item, meta in empty:
            try:
                if meta["kind"] == "loaded":
                    layer = QgsProject.instance().mapLayer(meta["layer_id"])
                    if layer is None:
                        raise Exception("The project layer is no longer available")
                    if self.delete_radio.isChecked():
                        QgsProject.instance().removeMapLayer(layer.id())
                        # Project removal does not delete the underlying file.
                        item.setText(3, "Removed from project")
                    else:
                        new_name = self._with_suffix(layer.name())
                        layer.setName(new_name)
                        item.setText(3, "Project layer name updated")
                else:
                    if self.delete_radio.isChecked():
                        self._delete_disk_layer(meta)
                    else:
                        self._mark_disk_layer(meta)
                    item.setText(3, "Completed")
                successes += 1
            except Exception as exc:
                failures.append("%s: %s" % (item.text(0), exc))
                item.setText(3, "Failed")
        msg = "Berhasil: %d\nFailed: %d" % (successes, len(failures))
        if failures:
            msg += "\n\n" + "\n".join(failures[:12])
        QMessageBox.information(self.dialog, "Hasil pemrosesan", msg)

    @staticmethod
    def _with_suffix(name):
        return name if name.lower().endswith("_empty") else name + "_empty"

    def _mark_disk_layer(self, meta):
        path, layer_name = meta["path"], meta["layer_name"]
        ext = os.path.splitext(path)[1].lower()
        driver_name = meta.get("driver", "")
        if ext == ".shp":
            base, _ = os.path.splitext(path)
            newbase = self._with_suffix(base)
            directory = os.path.dirname(path)
            stem = os.path.basename(base)
            matches = [f for f in os.listdir(directory)
                       if os.path.splitext(f)[0].lower() == stem.lower()]
            if not matches:
                raise Exception("Shapefile components were not found")
            for filename in matches:
                old = os.path.join(directory, filename)
                new = os.path.join(directory, self._with_suffix(os.path.splitext(filename)[0]) + os.path.splitext(filename)[1])
                if os.path.exists(new):
                    raise Exception("Target name already exists: " + new)
            for filename in matches:
                old = os.path.join(directory, filename)
                new = os.path.join(directory, self._with_suffix(os.path.splitext(filename)[0]) + os.path.splitext(filename)[1])
                os.rename(old, new)
            return

        # For GPKG and FileGDB, copy the empty layer under a suffixed name,
        # then delete the old layer. This preserves the layer schema.
        ds = ogr.Open(path, 1)
        if ds is None:
            raise Exception("The dataset could not be opened for writing")
        new_name = self._with_suffix(layer_name)
        if ds.GetLayerByName(new_name) is not None:
            ds = None
            raise Exception("Target layer already exists: " + new_name)
        src = ds.GetLayerByName(layer_name)
        if src is None:
            ds = None
            raise Exception("Source layer was not found")
        driver = ogr.GetDriverByName(driver_name)
        options = []
        copied = ds.CopyLayer(src, new_name, options)
        if copied is None:
            ds = None
            raise Exception("Failed to copy the empty layer")
        copied = None
        idx = None
        for i in range(ds.GetLayerCount()):
            if ds.GetLayerByIndex(i).GetName() == layer_name:
                idx = i
                break
        if idx is None or ds.DeleteLayer(idx) != 0:
            ds = None
            raise Exception("The new layer was created, but the original layer could not be deleted. Please inspect the dataset.")
        ds = None

    def _delete_disk_layer(self, meta):
        path, layer_name = meta["path"], meta["layer_name"]
        ext = os.path.splitext(path)[1].lower()
        if ext == ".shp":
            base = os.path.splitext(path)[0]
            directory = os.path.dirname(path)
            stem = os.path.basename(base)
            matches = [f for f in os.listdir(directory)
                       if os.path.splitext(f)[0].lower() == stem.lower()]
            for filename in matches:
                os.remove(os.path.join(directory, filename))
            return
        ds = ogr.Open(path, 1)
        if ds is None:
            raise Exception("The dataset could not be opened for writing")
        idx = None
        for i in range(ds.GetLayerCount()):
            if ds.GetLayerByIndex(i).GetName() == layer_name:
                idx = i; break
        if idx is None:
            ds = None
            raise Exception("Layer was not found")
        result = ds.DeleteLayer(idx)
        ds = None
        if result != 0:
            raise Exception("The data provider failed to delete the layer")

