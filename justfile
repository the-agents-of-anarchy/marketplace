# Run the plugin tests
test:
    uv run --with pytest pytest -q peers/tests transport-sendmessage/tests transport-estafette/tests commons/tests

# Lab server on Hetzner: mosh terminal, SSH shell, message-socket forwarding
mod remote
