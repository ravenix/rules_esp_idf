"""SDK-owned operator entry; the consuming executable binds its package in runfiles."""

import sys

from esp_idf.private.runtime.flash_command import esp_idf_run_flash_command

if __name__ == "__main__":
    esp_idf_run_flash_command(sys.argv[1:])
