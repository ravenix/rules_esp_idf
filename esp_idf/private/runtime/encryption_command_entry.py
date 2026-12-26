"""SDK-owned offline-encryption operator entry."""

import sys

from esp_idf.private.runtime.encryption_command import esp_idf_run_encrypt_command

if __name__ == "__main__":
    esp_idf_run_encrypt_command(sys.argv[1:])
