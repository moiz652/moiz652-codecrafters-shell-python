import sys
import os
import subprocess


def main():
    # REPL
    # run prompt indefinitely
    while True:
        # TODO: Uncomment the code below to pass the first stage
        sys.stdout.write("$ ")
        pass

        # Take user input.
        cmd = input()

        # Eval
        if cmd == 'exit':
            break
        elif cmd == 'pwd':
            print(os.getcwd())
        elif cmd.startswith("echo "):
            print(f"{cmd[5:]}")
        elif cmd.startswith("type "):
            type_command(cmd)
        elif cmd.startswith("cd "):
            path = cmd[3:].strip()
            path = os.path.expanduser(path)
            if os.path.exists(path):
                os.chdir(path)
            else:
                print(f"cd: {path}: No such file or directory")

        else:
            try:
                cmd_args = cmd.split(" ")
                subprocess.run(cmd_args)
            except FileNotFoundError:
                print(f"{cmd_args[0]}: command not found")

def type_command(cmd):

    builtin_cmd = ["type", "echo", "exit", "pwd", "cd"]
    cmd = cmd.split(" ")[1]
    if cmd in builtin_cmd:
        print(f"{cmd} is a shell builtin")
        return

    else:
        path_env = os.environ.get("PATH","")
        paths = path_env.split(os.pathsep)

        # to make sure it run on both linux and windows
        extensions = ["", ".exe"]

        for directory in paths:
            for ext in extensions:
                p = os.path.join(directory, cmd + ext)
                if os.path.exists(p) and os.access(p, os.X_OK):
                    print(f"{cmd} is {p}")
                    return

        print(f"{cmd}: not found")



if __name__ == "__main__":
    main()
