# Weiser mapped water

The optional GLB adds a static, 10%-opacity surface to the NAIP scene over the mapped interior of permanent water. The ESA WorldCover 2021 v200 raster supplies class 80, at 10 m spacing. The 2021/2022 photography and the 2021 classification can disagree near shorelines. The mesh omits each water cell touching a land cell along an edge or corner. Islands, bars and adjacent land stay visible in the underlying photograph. Water boundaries are classifications, with uncertainty at pixel scale.

Run `python3 -B tools/ecosystem_water/build_water.py` after producing the corridor GLB and the WorldCover subset. It reads the original two source triangles for each retained pixel and offsets them vertically by 0.15 m for display. The mesh uses the same local-metre coordinate system as the corridor. The height offset and the material's specular response are graphical effects. Stage, depth and velocity require separate hydrologic evidence.

In the web scene, load `layers/weiser-water.glb` at the terrain’s identity transform and honor its glTF alpha blending. For Unreal, put the GLB in the folder identified by `SNAKE_ECOSYSTEM_BUILD` and run `weiser_water.py` in the existing staged Weiser project after importing the terrain. The native material keeps aerial colors visible and uses static specular lighting. The actor has collision and shadow casting disabled.

Source credit: ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, CC BY 4.0. Terrain: USGS 3DEP. The receipt records both inputs’ hashes and the mapped and rendered areas.
