from app.engine.tools import tool_path, detect_tools


def test_tool_path_encuentra_binario_del_path():
    # 'python3' existe en cualquier entorno de test
    assert tool_path("python3") is not None


def test_tool_path_devuelve_none_para_inexistente():
    assert tool_path("no-existe-xyz-123") is None


def test_detect_tools_tiene_las_cuatro_claves():
    tools = detect_tools()
    assert set(tools) == {"pngquant", "oxipng", "cjpeg", "jpegoptim"}
    assert all(v is None or isinstance(v, str) for v in tools.values())
