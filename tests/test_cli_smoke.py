from autoresearch.cli import build_parser


def test_parser_has_init_project_command():
    parser = build_parser()
    args = parser.parse_args(["init-project", "/tmp/example", "--name", "Example"])
    assert args.command == "init-project"
    assert args.project_path == "/tmp/example"
    assert args.name == "Example"
