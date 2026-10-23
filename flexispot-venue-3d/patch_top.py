# -*- coding: utf-8 -*-
"""从已保存的 flexispot_venue.blend 快速补渲俯视图"""
import bpy

bpy.ops.wm.open_mainfile(filepath=r"D:\ProgramData\work Buddy\2026-10-20-13-29-40\flexispot_3d_compact2\flexispot_venue.blend")
scene = bpy.context.scene

cd = bpy.data.cameras.new('TopCam')
cd.lens = 40
co = bpy.data.objects.new('TopCam', cd)
co.location = (8.50, 5.30, 26.0)
scene.collection.objects.link(co)
tgt = bpy.data.objects.new('TopTgt', None)
tgt.location = (8.50, 5.31, 0.0)
scene.collection.objects.link(tgt)
con = co.constraints.new('TRACK_TO')
con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
scene.camera = co

scene.render.resolution_x = 1400
scene.render.resolution_y = 1750
scene.render.filepath = r"D:\ProgramData\work Buddy\2026-10-20-13-29-40\flexispot_3d_compact2\preview_venue_top.png"
bpy.ops.render.render(write_still=True)
print('TOP RENDERED')
