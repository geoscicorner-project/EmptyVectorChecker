# EmptyVectorChecker

**EmptyVectorChecker** is a QGIS plugin by **GeosciCorner-Project** for finding vector layers and feature classes that contain zero features.

## Features
- Scan vector layers already loaded in the current QGIS project.
- Scan vector datasets directly from disk without loading them into the project.
- Supports File Geodatabases (`.gdb`), GeoPackages (`.gpkg`), and Shapefiles (`.shp`).
- Reports feature counts and identifies empty layers.
- Mark empty layers with an `_empty` suffix or delete them after confirmation.

## Data source selection
- **File Geodatabase:** select the `.gdb` directory.
- **GeoPackage:** select the `.gpkg` file.
- **Shapefile:** select the folder containing the `.shp` files.

## Installation
1. Open QGIS.
2. Select **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Choose the EmptyVectorChecker ZIP package.
4. Enable the plugin and open it from the Plugins menu or toolbar.

## Usage
1. Choose whether to scan layers in the current project, datasets on disk, or both.
2. Select the relevant data source.
3. Click **Scan**.
4. Review feature counts and identify rows marked **EMPTY**.
5. Choose **Mark with _empty suffix** or **Delete empty data**.
6. Confirm the operation.

## Important notes
- Back up data before renaming or deleting datasets.
- For Shapefiles, all companion files sharing the same base name are renamed or deleted together.
- For GeoPackages and File Geodatabases, marking an empty layer creates a suffixed copy and then removes the original layer.
- Removing a layer from the QGIS project does not delete its source dataset.
- Always test the plugin on copies of production data first.

## Author and repository
- Author: [GeosciCorner-Project](https://plugins.qgis.org/plugins/author/GeosciCorner-Project/)
- Repository: https://github.com/geoscicorner-project/EmptyVectorChecker
- Issue tracker: https://github.com/geoscicorner-project/EmptyVectorChecker/issues

## License
GPL-2.0-or-later
