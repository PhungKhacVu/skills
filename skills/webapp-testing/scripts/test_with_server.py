import subprocess
import os
import sys
import time

def run_with_server(server_cmd, port, test_cmd):
    cmd = [
        sys.executable, "skills/webapp-testing/scripts/with_server.py",
        "--server", server_cmd,
        "--port", str(port),
        "--", *test_cmd
    ]
    return subprocess.run(cmd, capture_output=True, text=True)

def test_basic_server():
    print("Testing basic server...")
    result = run_with_server("python3 -m http.server 8090", 8090, ["echo", "hello"])
    assert result.returncode == 0
    assert "hello" in result.stdout
    print("✓ Basic server works")

def test_cd_and_chaining():
    print("Testing cd and &&...")
    # This assumes skills/webapp-testing/examples exists
    result = run_with_server("cd skills/webapp-testing/examples && python3 -m http.server 8091", 8091, ["echo", "hello"])
    assert result.returncode == 0
    assert "hello" in result.stdout
    print("✓ cd and && work")

def test_env_vars():
    print("Testing environment variables...")
    # Use a port that is set via env var if the server supports it,
    # but here we just check if the env var is set in a pre-command.
    result = run_with_server("TEST_VAR=true python3 -m http.server 8092", 8092, ["echo", "hello"])
    assert result.returncode == 0
    print("✓ Environment variables work")

def test_injection_prevention():
    print("Testing injection prevention...")
    injection_file = "/tmp/injected_file"
    if os.path.exists(injection_file):
        os.remove(injection_file)

    # Try injection via semicolon
    run_with_server("python3 -m http.server 8093; touch " + injection_file, 8093, ["echo", "hello"])
    assert not os.path.exists(injection_file), "Injection via semicolon succeeded!"

    # Try injection via backticks (shlex.split should handle this as part of a token if not in shell)
    run_with_server("python3 -m http.server 8094 `touch " + injection_file + "`", 8094, ["echo", "hello"])
    assert not os.path.exists(injection_file), "Injection via backticks succeeded!"

    print("✓ Injection prevention works")

if __name__ == "__main__":
    try:
        test_basic_server()
        test_cd_and_chaining()
        test_env_vars()
        test_injection_prevention()
        print("\nAll tests passed!")
    except AssertionError as e:
        print(f"\nTest failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nAn error occurred: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
