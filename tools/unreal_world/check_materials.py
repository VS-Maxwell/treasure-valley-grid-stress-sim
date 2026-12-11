"""Verify vertex colors actually drive each basin material; optionally repair old assets."""
import json
import os
from pathlib import Path
import unreal as ue

root = "/Game/SnakeBasin"
spec = {root+"/M_Elevation":ue.MaterialProperty.MP_BASE_COLOR,
        root+"/Hydrography/M_Mainstem":ue.MaterialProperty.MP_EMISSIVE_COLOR}
receipt = []
for path,prop in spec.items():
    material = ue.EditorAssetLibrary.load_asset(path)
    if material is None:
        raise RuntimeError("Missing "+path)
    node = ue.MaterialEditingLibrary.get_material_property_input_node(material,prop)
    changed = False
    if not isinstance(node,ue.MaterialExpressionVertexColor):
        if not os.environ.get("SNAKE_REPAIR_COLORS"):
            raise RuntimeError("Unconnected vertex colors on "+path)
        node = ue.MaterialEditingLibrary.create_material_expression(material,ue.MaterialExpressionVertexColor)
        if not ue.MaterialEditingLibrary.connect_material_property(node,"",prop):
            raise RuntimeError("Could not connect default vertex color output to "+path)
        ue.MaterialEditingLibrary.recompile_material(material)
        if not ue.EditorAssetLibrary.save_loaded_asset(material,False):
            raise RuntimeError("Could not save "+path)
        changed=True
    if not isinstance(ue.MaterialEditingLibrary.get_material_property_input_node(material,prop),
                      ue.MaterialExpressionVertexColor):
        raise RuntimeError("Verification failed for "+path)
    receipt.append({"material":path,"input":str(prop),"node":"MaterialExpressionVertexColor","changed":changed})
print("SNAKE_BASIN_MATERIALS",json.dumps(receipt))
Path(os.environ["SNAKE_BASIN_BUILD"],"material-check.json").write_text(json.dumps(receipt,indent=2)+"\n")
