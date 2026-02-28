"""Map ingest adapter framework and import pipeline.

This package provides:
  - BaseAdapter: abstract interface for source adapters.
  - CustomGeoJSONAdapter: imports canonical MapBundle v1 GeoJSON.
  - HustmapAdapter: converts hustmap snapshot → MapBundle v1 → staging.
  - ImportPipeline: validation → staged full rebuild → activation.
"""
