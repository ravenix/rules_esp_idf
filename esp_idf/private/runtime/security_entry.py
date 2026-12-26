"""SDK snapshot guard for the isolated security artifact runtime."""

from esp_idf.private.runtime.checked_entry import esp_idf_check_arguments
from esp_idf.private.runtime.security import esp_idf_main


if __name__ == "__main__":
    esp_idf_check_arguments()
    esp_idf_main()
