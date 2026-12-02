"""Wire protocol shared by Blender skill scripts and run_in_blender.py.

Source of truth: shared/_proto.py. Copies in skills/*/scripts/ are synced by
tools/sync_shared.py - never edit a copy. Kept free of `bpy` so host-side tools
can import it too.
"""

MARK = "@@JSON@@"
