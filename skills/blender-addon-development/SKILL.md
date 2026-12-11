---
name: blender-addon-development
description: Write or debug a Blender add-on or extension with an operator, panel, bpy.props, preferences or modal tools. Use for registration errors, manifest validation, package builds, bundled wheels and reload tests.
license: MIT
metadata:
  author: blender-agent-skills
  version: "2.0.0"
---

# Develop a Blender extension

Start from the [manifest](assets/addon_template/blender_manifest.toml), [registration module](assets/addon_template/__init__.py), [operator](assets/addon_template/operators.py) and [panel](assets/addon_template/ui.py). Copy the template into a project directory before editing. For an existing extension, reproduce the failing operator, registration phase or UI context before restructuring it.

## Define the contract

- Pick a stable lowercase package ID. Replace `my_tool` and `MYTOOL` consistently in class names, properties, panel buttons and operator IDs. Set the maintainer, license, tagline and lowest Blender version actually supported in the manifest. Use package-relative imports and `__package__` for preferences.
- Define what moves or changes, which objects stay untouched, how locked and linked data are handled, whether coordinates are local or world, and what one Undo operation reverts. The example changes each editable object's parent-space location. Selecting a parent and child can move the child twice in world space.
- Keep registration free of scene edits, file writes and network access. Declare required permissions with reasons. Respect `bpy.app.online_access`. Bundle compatible wheels in the manifest when required and test on each target platform.

## Implement and unwind

1. Register property groups before the types that depend on them. Use annotated class properties such as `distance: bpy.props.FloatProperty(unit="LENGTH")`. On an existing RNA type assign a `PointerProperty`. Check the property name is free and read it through attribute access.
2. Keep `poll` cheap and check the actual mode, selection and context. Use `invoke` to seed values or open a dialog. Put the operation in `execute` so background tests can supply arguments directly. Return `{"CANCELLED"}` before mutation for invalid inputs. Use `REGISTER` and `UNDO` for reversible data edits.
3. Draw from current context. Never retain object pointers across undo or a file change. For modal tools, store timer and draw handles per invocation. Remove them on finish, cancellation and errors. Avoid editing data from draw callbacks.
4. Reverse every registration on disable. Remove menu callbacks, handlers, draw hooks, timers, keymaps and RNA properties before dependent classes. Roll back partial registration on exceptions. For 5.3-only APIs such as `UILayout.label_multiline`, supply a 5.2 fallback or declare a matching minimum.

## Verify the packaged code

```bash
python skills/blender-core/scripts/run_in_blender.py --tool check_addon --require-pass -- --source-dir ./my_tool
python skills/blender-core/scripts/run_in_blender.py --tool check_addon --require-pass -- --source-dir ./my_tool --exercise
```

The first command builds a temporary archive with Blender and compiles the packaged Python files. Review `stage`, `error` and `log_tail` if the check fails. Verify the manifest ID, file count and permissions.

Use `--exercise` **only for code you trust**. It imports the packaged module with the current user's permissions in a disposable background process. It runs two register/unregister cycles and checks for changes to registered types, common RNA properties and application handlers. Review `added` and `removed`. A headless package import cannot verify menu or keymap cleanup, installed dependencies, drawing, modal interaction or preferences persistence.

Exercise one valid and one rejected operation, assert actual data changes, and test Undo, redo, cancellation and re-enable in the intended editor. For a requested archive, create the destination directory and run

```bash
blender --factory-startup --command extension validate ./my_tool
blender --factory-startup --command extension build --source-dir ./my_tool --output-dir ./dist
```

Report the Blender build, archive path, tested operators and remaining UI checks. Installation into a user profile is a separate action.
