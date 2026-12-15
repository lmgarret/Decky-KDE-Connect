def test_main_imports():
    import main

    assert hasattr(main.Plugin, "set_enabled")


def test_build_wires_backend(monkeypatch):
    import pwd

    import main

    monkeypatch.setattr(main.pwd, "getpwnam", lambda name: pwd.getpwuid(0))
    backend = main._build()
    assert isinstance(backend, main.Backend)
    assert backend.supervisor.state == "stopped"
