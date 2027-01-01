#!/usr/bin/env python3
"""Execute a script in the OpenRA-bundled native Lua 5.1 interpreter."""
import ctypes,os,sys
if len(sys.argv)!=4:sys.exit("Usage: run-lua51.py /path/to/lua51.so timeline.lua fireworks.lua")
lib=ctypes.CDLL(os.path.abspath(sys.argv[1]))
lib.luaL_newstate.restype=ctypes.c_void_p
lib.luaL_openlibs.argtypes=[ctypes.c_void_p]
lib.luaL_loadfile.argtypes=[ctypes.c_void_p,ctypes.c_char_p];lib.luaL_loadfile.restype=ctypes.c_int
lib.lua_pcall.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_int,ctypes.c_int];lib.lua_pcall.restype=ctypes.c_int
lib.lua_tolstring.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p];lib.lua_tolstring.restype=ctypes.c_char_p
lib.lua_close.argtypes=[ctypes.c_void_p]
os.environ["FIREWORKS_SCRIPT"]=os.path.abspath(sys.argv[3]);L=lib.luaL_newstate()
try:
    lib.luaL_openlibs(L)
    rc=lib.luaL_loadfile(L,os.fsencode(os.path.abspath(sys.argv[2]))) or lib.lua_pcall(L,0,0,0)
    if rc:sys.exit(lib.lua_tolstring(L,-1,None).decode(errors="replace"))
finally:lib.lua_close(L)
