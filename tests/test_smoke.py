def test_main_imports():
    import main

    assert hasattr(main.Plugin, "set_enabled")
