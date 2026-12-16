"""Start the native Responses host after validating local configuration."""

from .server import create_host, validate_environment


def main() -> None:
    validate_environment()
    create_host().run()


if __name__ == "__main__":
    main()
