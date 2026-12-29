import bpy

def defer_action(action):
    bpy.app.timers.register(action, first_interval=0.1)