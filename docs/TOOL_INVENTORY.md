# Upstream tool inventory

Source-marker matches are navigation aids, not verification guarantees.

| Tool | Registry mutation | Implementation |
| --- | --- | --- |
| `connect_solidworks` | False | `solidworks_mcp\automation\base.py:277 (connect)` |
| `get_solidworks_info` | False | server dispatch / external worker |
| `get_environment_status` | False | `solidworks_mcp\server.py:2833 (_get_environment_status)` |
| `create_new_part` | True | `solidworks_mcp\automation\documents.py:90 (create_new_part)` |
| `create_new_assembly` | True | `solidworks_mcp\automation\documents.py:125 (create_new_assembly)` |
| `open_document` | True | `solidworks_mcp\automation\documents.py:190 (open_document)` |
| `save_document` | True | `solidworks_mcp\automation\documents.py:239 (save_document)` |
| `close_document` | True | `solidworks_mcp\automation\documents.py:372 (close_document)` |
| `get_document_info` | False | `solidworks_mcp\automation\documents.py:403 (get_document_info)` |
| `list_open_documents` | False | `solidworks_mcp\automation\documents.py:461 (list_open_documents)` |
| `create_sketch` | True | `scripts\runtime_compat.py:61 (create_sketch)` |
| `create_sketch_on_face` | True | `solidworks_mcp\automation\sketches.py:115 (create_sketch_on_face)` |
| `draw_line` | True | `solidworks_mcp\automation\sketches.py:199 (draw_line)` |
| `draw_circle` | True | `solidworks_mcp\automation\sketches.py:249 (draw_circle)` |
| `draw_rectangle` | True | `solidworks_mcp\automation\sketches.py:298 (draw_rectangle)` |
| `draw_arc` | True | `solidworks_mcp\automation\sketches.py:350 (draw_arc_center)` |
| `draw_polygon` | True | `solidworks_mcp\automation\sketches.py:416 (draw_polygon)` |
| `sketch_contour` | True | `solidworks_mcp\automation\geometry_probe.py:467 (sketch_contour)` |
| `extrude_sketch` | True | `solidworks_mcp\automation\features.py:160 (extrude_sketch)` |
| `cut_extrude` | True | `solidworks_mcp\automation\features.py:294 (cut_extrude)` |
| `advanced_extrude` | True | `solidworks_mcp\automation\advanced_features.py:1006 (advanced_extrude)` |
| `advanced_cut` | True | `solidworks_mcp\automation\advanced_features.py:1064 (advanced_cut)` |
| `fillet_edges` | True | `solidworks_mcp\automation\more_features.py:446 (fillet_edges)` |
| `chamfer_edges` | True | `solidworks_mcp\automation\more_features.py:499 (chamfer_edges)` |
| `revolve_boss` | True | `solidworks_mcp\automation\more_features.py:145 (revolve_boss)` |
| `shell` | True | `solidworks_mcp\automation\more_features.py:240 (shell)` |
| `reference_plane` | True | `solidworks_mcp\automation\more_features.py:303 (reference_plane)` |
| `reference_axis` | True | `solidworks_mcp\automation\more_features.py:374 (reference_axis)` |
| `linear_pattern` | True | `solidworks_mcp\automation\more_features.py:557 (linear_pattern)` |
| `circular_pattern` | True | `solidworks_mcp\automation\more_features.py:638 (circular_pattern)` |
| `mirror_feature` | True | `solidworks_mcp\automation\more_features.py:704 (mirror_feature)` |
| `export_file` | True | `solidworks_mcp\automation\more_features.py:835 (export_file)` |
| `list_features` | False | `solidworks_mcp\server.py:2689 (_list_features_fixed)` |
| `delete_feature` | True | `solidworks_mcp\automation\advanced_features.py:252 (delete_feature)` |
| `rename_feature` | True | `solidworks_mcp\automation\advanced_features.py:286 (rename_feature)` |
| `get_feature_status` | False | `solidworks_mcp\automation\advanced_features.py:324 (get_feature_status)` |
| `list_bodies` | False | `solidworks_mcp\automation\bodies.py:109 (list_bodies)` |
| `show_body` | True | `solidworks_mcp\automation\bodies.py:135 (set_body_visibility)` |
| `hide_body` | True | `solidworks_mcp\automation\bodies.py:135 (set_body_visibility)` |
| `rename_body` | True | `solidworks_mcp\automation\bodies.py:171 (rename_body)` |
| `set_body_transparency` | True | `solidworks_mcp\automation\bodies.py:244 (set_body_transparency)` |
| `set_body_color` | True | `solidworks_mcp\automation\bodies.py:294 (set_body_color)` |
| `body_volume` | False | `solidworks_mcp\automation\bodies.py:389 (body_volume)` |
| `check_clearance` | False | `solidworks_mcp\automation\bodies.py:438 (check_clearance)` |
| `probe_ray` | False | `solidworks_mcp\automation\geometry_probe.py:109 (probe_ray)` |
| `probe_rays` | False | `solidworks_mcp\automation\geometry_probe.py:154 (probe_rays)` |
| `select_face_by_ray` | False | `solidworks_mcp\automation\geometry_probe.py:318 (select_face_by_ray)` |
| `probe_section` | False | `solidworks_mcp\automation\geometry_probe.py:208 (probe_section)` |
| `take_screenshot` | False | `solidworks_mcp\automation\view.py:1192 (take_screenshot)` |
| `section_screenshot` | False | `solidworks_mcp\automation\view.py:1305 (section_screenshot)` |
| `zoom_to` | False | `solidworks_mcp\automation\view.py:766 (zoom_to)` |
| `normal_to_sketch` | False | `solidworks_mcp\automation\view.py:510 (orient_normal_to_active_sketch)` |
| `set_view_orientation` | False | `solidworks_mcp\automation\view.py:440 (set_view_orientation)` |
| `close_sketch` | True | `solidworks_mcp\server.py:2732 (_close_sketch_handler)` |
| `get_sketch_status` | False | `solidworks_mcp\server.py:2766 (_get_sketch_status_handler)` |
| `fix_freeze_bar` | True | `solidworks_mcp\server.py:2816 (_fix_freeze_bar_handler)` |
| `set_units` | True | server dispatch / external worker |
| `execute_python` | True | `solidworks_mcp\server.py:2566 (_execute_python_fixed)`; `solidworks_mcp\automation\base.py:83 (_result)` |
| `execute_python_async` | True | `solidworks_mcp\server.py:2626 (_execute_python_async)`; `solidworks_mcp\automation\base.py:83 (_result)` |
| `get_job_result` | False | `solidworks_mcp\server.py:2651 (_get_job_result)` |
| `list_jobs` | False | server dispatch / external worker |
| `run_transaction` | True | `solidworks_mcp\automation\transactions.py:383 (run_transaction)` |
| `execute_cad_plan` | True | `solidworks_mcp\automation\transactions.py:563 (execute_cad_plan)` |
| `create_parametric_sketch` | True | `scripts\runtime_compat.py:971 (create_parametric_sketch)` |
| `add_dimensions_batch` | True | `solidworks_mcp\automation\parametric.py:691 (add_dimensions_batch)` |
| `analyze_sketch_dof` | False | `solidworks_mcp\automation\parametric.py:1413 (analyze_sketch_dof)` |
| `get_session_metrics` | False | `solidworks_mcp\automation\transactions.py:584 (get_session_metrics)` |
| `get_capabilities` | False | `solidworks_mcp\automation\transactions.py:588 (get_capabilities)` |
| `recover_environment` | True | `solidworks_mcp\automation\transactions.py:654 (recover_environment)` |
| `image_to_sketch` | True | `solidworks_mcp\automation\vectorization.py:2568 (image_to_sketch)` |
| `export_sketch_geometry` | False | `solidworks_mcp\automation\parametric.py:2218 (export_sketch_geometry)` |
| `render_sketch_svg` | False | `solidworks_mcp\automation\parametric.py:2435 (render_sketch_svg)` |
| `compare_sketches` | False | `solidworks_mcp\automation\parametric.py:2714 (compare_sketches)` |
| `compare_sketch_to_reference` | False | `solidworks_mcp\automation\vectorization.py:3506 (compare_sketch_to_reference)` |
| `compare_sketch_to_image` | False | `solidworks_mcp\automation\vectorization.py:3647 (compare_sketch_to_image)` |
| `create_revolved_body` | True | `solidworks_mcp\automation\high_level.py:96 (create_revolved_body)` |
| `create_swept_member` | True | `solidworks_mcp\automation\high_level.py:726 (create_swept_member)` |
| `create_multibody_insert` | True | `solidworks_mcp\automation\high_level.py:1041 (create_multibody_insert)` |
| `create_semantic_primitive` | True | `solidworks_mcp\automation\high_level.py:1209 (create_semantic_primitive)` |
| `export_bundle` | True | `solidworks_mcp\automation\high_level.py:1711 (export_bundle)` |
| `compare_body_silhouette_to_image` | False | `solidworks_mcp\automation\high_level.py:2109 (compare_body_silhouette_to_image)` |
| `sync_model_graph` | True | `solidworks_mcp\automation\transactions.py:689 (sync_model_graph)` |
