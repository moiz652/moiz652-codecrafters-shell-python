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
            print(f"{command[4:]}")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()
