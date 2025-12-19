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
        try:
            cmd = input()
        except EOFError:
            break

        args = []
        buffer = ""
        flag = False

        for chr in cmd:
            # Handle both single and double quotes
            if chr == "'" or chr == '"':
                flag = not flag
                continue

            # If space And we are NOT inside quotes, split the word
            if chr == " " and flag == False:
                if buffer:
                    args.append(buffer)
                    buffer = ""
            else:
                buffer += chr

        # Append the last word if it exists
        if buffer:
            args.append(buffer)

        # skip empty inputs
        if not args:
            continue


        # Eval
        cmd = args[0]

        if cmd == 'exit':
            break

        elif cmd == 'pwd':
            print(os.getcwd())

        elif cmd == "echo":
            print(" ".join(args[1:]))

        elif cmd == "type":
            if len(args) > 1:
                type_command(args[0])
            else:
                print("type: is missing argument")

        elif cmd == "cd":
            if len(args) > 1:
                path = args[1]
                path = os.path.expanduser(path)
                if os.path.exists(path):
                    os.chdir(path)
                else:
                    print(f"cd: {path}: No such file or directory")

        else:
            try:

                subprocess.run(args)
            except FileNotFoundError:
                print(f"{cmd}: command not found")

def type_command(target):

    builtin_cmd = ["type", "echo", "exit", "pwd", "cd"]

    if target in builtin_cmd:
        print(f"{target} is a shell builtin")
        return

    path_env = os.environ.get("PATH","")
    paths = path_env.split(os.pathsep)

    # to make sure it run on both linux and windows
    extensions = ["", ".exe"]

    for directory in paths:
        for ext in extensions:
            full_path = os.path.join(directory, target + ext)
            if os.path.exists(full_path) and os.access(full_path, os.X_OK):
                print(f"{target} is {full_path}")
                return

    print(f"{target}: not found")



if __name__ == "__main__":
    main()
