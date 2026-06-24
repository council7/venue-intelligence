"""Legacy entry point — secrets are read on demand via app.utils.config."""

import logging

logger = logging.getLogger(__name__)


def load_secrets_to_env() -> None:
    """No-op. Secrets are accessed via app.utils.config.get_secret()."""
    logger.debug("load_secrets_to_env() is deprecated; using on-demand secret access")
