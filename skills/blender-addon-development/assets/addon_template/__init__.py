"""My Tool - Blender extension template (4.2+ extension format, verified on 5.3)."""
import bpy

from . import operators, ui

classes = (
    operators.MYTOOL_PG_settings,
    operators.MYTOOL_OT_offset_selected,
    ui.MYTOOL_PT_main,
    ui.MYTOOL_AP_preferences,
)


def register():
    if hasattr(bpy.types.Scene, "my_tool"):
        raise RuntimeError("Scene.my_tool is already registered. Use a unique property name.")
    registered = []
    try:
        for cls in classes:
            bpy.utils.register_class(cls)
            registered.append(cls)
        bpy.types.Scene.my_tool = bpy.props.PointerProperty(type=operators.MYTOOL_PG_settings)
        bpy.types.VIEW3D_MT_object.append(ui.menu_func)
    except Exception:
        if hasattr(bpy.types.Scene, "my_tool"):
            del bpy.types.Scene.my_tool
        for cls in reversed(registered):
            bpy.utils.unregister_class(cls)
        raise


def unregister():
    bpy.types.VIEW3D_MT_object.remove(ui.menu_func)
    del bpy.types.Scene.my_tool
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
