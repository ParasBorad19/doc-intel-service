import logging

def setup_logger():
    logger = logging.getLogger("doc-intel")
    logger.setLevel(logging.INFO)

    handler = logging.StreamHandler()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger


logger = setup_logger()

def log_with_envelope(logger, envelope_id: str, message: str):
    logger.info(f"[envelope_id={envelope_id}] {message}")