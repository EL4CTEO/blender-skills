import bpy
from bpy.props import EnumProperty, FloatProperty


class MYTOOL_PG_settings(bpy.types.PropertyGroup):
    distance: FloatProperty(name="Distance", default=0.1, min=0.0, soft_max=10.0, unit="LENGTH")
    axis: EnumProperty(name="Axis", items=(("X", "X", ""), ("Y", "Y", ""), ("Z", "Z", "")), default="Z")


class MYTOOL_OT_offset_selected(bpy.types.Operator):
    """Offset each editable selection in its parent space"""  # tooltip
    bl_idname = "my_tool.offset_selected"
    bl_label = "Offset Selected"
    bl_options = {"REGISTER", "UNDO"}  # UNDO: one undo step; REGISTER: redo panel

    distance: FloatProperty(name="Distance", default=0.1, unit="LENGTH")
    axis: EnumProperty(name="Axis", items=(("X", "X", ""), ("Y", "Y", ""), ("Z", "Z", "")), default="Z")

    @classmethod
    def poll(cls, context):
        return (context.scene is not None and context.mode == "OBJECT" and
                any(ob.is_editable for ob in getattr(context, "selected_objects", ())))

    def invoke(self, context, event):
        s = context.scene.my_tool  # start from the panel settings
        self.distance, self.axis = s.distance, s.axis
        return self.execute(context)

    def execute(self, context):
        i = "XYZ".index(self.axis)
        targets = [ob for ob in context.selected_objects if ob.is_editable and not ob.lock_location[i]]
        if not targets:
            self.report({"WARNING"}, f"No editable objects with unlocked {self.axis} location")
            return {"CANCELLED"}
        for ob in targets:
            ob.location[i] += self.distance
        addon = context.preferences.addons.get(__package__)
        detail = f" along {self.axis} by {self.distance:g}" if addon and addon.preferences.verbose else ""
        self.report({"INFO"}, f"Moved {len(targets)} objects{detail}")
        return {"FINISHED"}
