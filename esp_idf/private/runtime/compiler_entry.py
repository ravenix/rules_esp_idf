"""Standard SDK snapshot guard with a compiler-only implementation closure."""

from esp_idf.private.runtime.checked_entry import esp_idf_check_arguments
from esp_idf.private.runtime.compiler import esp_idf_main


if __name__ == "__main__":
    esp_idf_check_arguments()
    esp_idf_main()
