#!/usr/bin/env python3
"""
Start one or more servers, wait for them to be ready, run a command, then clean up.

Usage:
    # Single server
    python scripts/with_server.py --server "npm run dev" --port 5173 -- python automation.py
    python scripts/with_server.py --server "npm start" --port 3000 -- python test.py

    # Multiple servers
    python scripts/with_server.py \
      --server "cd backend && python server.py" --port 3000 \
      --server "cd frontend && npm run dev" --port 5173 \
      -- python test.py
"""

import subprocess
import socket
import time
import sys
import argparse
import shlex
import os

def is_server_ready(port, timeout=30):
    """Wait for server to be ready by polling the port."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection(('localhost', port), timeout=1):
                return True
        except (socket.error, ConnectionRefusedError):
            time.sleep(0.5)
    return False


def main():
    parser = argparse.ArgumentParser(description='Run command with one or more servers')
    parser.add_argument('--server', action='append', dest='servers', required=True, help='Server command (can be repeated)')
    parser.add_argument('--port', action='append', dest='ports', type=int, required=True, help='Port for each server (must match --server count)')
    parser.add_argument('--timeout', type=int, default=30, help='Timeout in seconds per server (default: 30)')
    parser.add_argument('command', nargs=argparse.REMAINDER, help='Command to run after server(s) ready')

    args = parser.parse_args()

    # Remove the '--' separator if present
    if args.command and args.command[0] == '--':
        args.command = args.command[1:]

    if not args.command:
        print("Error: No command specified to run")
        sys.exit(1)

    # Parse server configurations
    if len(args.servers) != len(args.ports):
        print("Error: Number of --server and --port arguments must match")
        sys.exit(1)

    servers = []
    for cmd, port in zip(args.servers, args.ports):
        servers.append({'cmd': cmd, 'port': port})

    server_processes = []

    try:
        # Start all servers
        for i, server in enumerate(servers):
            print(f"Starting server {i+1}/{len(servers)}: {server['cmd']}")

            # Safely parse the command to support 'cd', '&&', and environment variables without shell=True.
            # This is a basic implementation to support the most common use cases while avoiding
            # the security risks of shell=True.
            tokens = shlex.split(server['cmd'])
            commands = []
            current_command = []
            for token in tokens:
                if token == '&&':
                    if current_command:
                        commands.append(current_command)
                    current_command = []
                else:
                    current_command.append(token)
            if current_command:
                commands.append(current_command)

            if not commands:
                raise RuntimeError(f"Empty server command: {server['cmd']}")

            cwd = os.getcwd()
            env = os.environ.copy()

            def run_safely(cmd_tokens, current_cwd, current_env, is_last=False):
                # Handle environment variables (e.g., PORT=3000 npm start)
                cmd_env = current_env.copy()
                actual_cmd = []
                for j, token in enumerate(cmd_tokens):
                    if '=' in token and not actual_cmd:
                        key, value = token.split('=', 1)
                        cmd_env[key] = value
                    else:
                        actual_cmd = cmd_tokens[j:]
                        break

                if not actual_cmd:
                    return None, current_cwd, cmd_env

                if actual_cmd[0] == 'cd':
                    if len(actual_cmd) > 1:
                        path = os.path.expanduser(actual_cmd[1])
                        new_cwd = os.path.abspath(os.path.join(current_cwd, path))
                        return None, new_cwd, cmd_env
                    return None, current_cwd, cmd_env

                if is_last:
                    # For the last command, we use Popen to keep it running
                    return subprocess.Popen(
                        actual_cmd,
                        shell=False,
                        cwd=current_cwd,
                        env=cmd_env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE
                    ), current_cwd, cmd_env
                else:
                    # For intermediate commands, we run them to completion
                    subprocess.run(
                        actual_cmd,
                        cwd=current_cwd,
                        env=cmd_env,
                        check=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE
                    )
                    return None, current_cwd, cmd_env

            # Execute all but the last command in the && chain
            for cmd_tokens in commands[:-1]:
                _, cwd, env = run_safely(cmd_tokens, cwd, env)

            # The last command is the one we keep the process for
            process, cwd, env = run_safely(commands[-1], cwd, env, is_last=True)
            if process is None:
                # This could happen if the last "command" was just a cd or env var assignment
                raise RuntimeError(f"Server command did not result in a running process: {server['cmd']}")
            server_processes.append(process)

            # Wait for this server to be ready
            print(f"Waiting for server on port {server['port']}...")
            if not is_server_ready(server['port'], timeout=args.timeout):
                raise RuntimeError(f"Server failed to start on port {server['port']} within {args.timeout}s")

            print(f"Server ready on port {server['port']}")

        print(f"\nAll {len(servers)} server(s) ready")

        # Run the command
        print(f"Running: {' '.join(args.command)}\n")
        result = subprocess.run(args.command)
        sys.exit(result.returncode)

    finally:
        # Clean up all servers
        print(f"\nStopping {len(server_processes)} server(s)...")
        for i, process in enumerate(server_processes):
            try:
                process.terminate()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            print(f"Server {i+1} stopped")
        print("All servers stopped")


if __name__ == '__main__':
    main()