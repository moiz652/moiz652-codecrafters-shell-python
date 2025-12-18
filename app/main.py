import sys
import os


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
        elif cmd.startswith("echo "):
            print(f"{cmd[5:]}")
        elif cmd.startswith("type "):
            type_command(cmd)
        else:
            print(f"{cmd}: command not found")

def type_command(cmd):

    builtin_cmd = ["type", "echo", "exit"]
    cmd = cmd.split(" ")[1]
    if cmd in builtin_cmd:
        print(f"{cmd} is a shell builtin")# if cmd in builtin_cmd else f"{cmd}: not found")

    else:
        path_env = os.environ.get("PATH")
        paths = path_env.split(os.pathsep)
        for directory in paths:
            p = os.path.join(directory, cmd)
            if os.path.exists(p) and os.access(p, os.X_OK):
                print(f"{cmd} is {p}")

        print(f"{cmd}: not found")



if __name__ == "__main__":
    main()
