"""SDK-owned local Secure Boot V1 provisioning entry."""

import sys

from esp_idf.private.runtime.provision_command import esp_idf_run_provision_command


if __name__ == "__main__":
    esp_idf_run_provision_command(sys.argv[1:])
