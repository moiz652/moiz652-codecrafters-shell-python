import sys


def main():
    # REPL
    # run prompt indefinitely
    while True:
        # TODO: Uncomment the code below to pass the first stage
        sys.stdout.write("$ ")
        pass

        # Take user input.
        command = input()

        # Eval
        if command == 'exit':
            break
        if "echo" in command:
            print(f"{command[5:]}")
        if "type" in command:
            type_command(command)
        else:
            print(f"{command}: command not found")

def type_command(command):
    # $ type echo

    builtin_cmd = ["type", "echo", "exit"]
    command = command.split(" ")[1]#command[5:]
    if builtin_cmd in command:
        print(f"{command} is a shell builtin")
    else:
        print(f"{command}: command not found")

if __name__ == "__main__":
    main()
