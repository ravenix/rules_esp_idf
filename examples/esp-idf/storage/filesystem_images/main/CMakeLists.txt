idf_component_register(SRCS "$ENV{IDF_PATH}/examples/get-started/hello_world/main/hello_world_main.c" REQUIRES spiffs fatfs)
spiffs_create_partition_image(spiffs ../spiffs FLASH_IN_PROJECT)
fatfs_create_rawflash_image(fat_raw ../fatfs FLASH_IN_PROJECT)
fatfs_create_spiflash_image(fat_wl ../fatfs FLASH_IN_PROJECT PRESERVE_TIME)
