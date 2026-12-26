"""Hash-pinned SDK assets, moving constraints and Python version requirements per series.

SDK digests are GitHub asset SHA-256 values or hashes of the full upstream ZIP.
URLs include submodules; GitHub-generated source archives are insufficient.
Constraints are fetched live and bound by content to generated Python snapshots.
"""

# Origin: Espressif espidf.constraints.vX.Y.txt endpoints; ADRs 0005/0007.
# Rationale: Reviewed per-series Python minor policy bootstraps resolution before SDK loading.
ESP_IDF_CONSTRAINTS = {
    series: struct(
        python_version = python_version,
        url = "https://dl.espressif.com/dl/esp-idf/espidf.constraints.v" + series + ".txt",
    )
    for series, python_version in {
        "5.0": "3.10",
        "5.1": "3.10",
        "5.2": "3.10",
        "5.3": "3.12",
        "5.4": "3.12",
        "5.5": "3.12",
        "6.0": "3.12",
        "6.1": "3.12",
    }.items()
}

# Origin: Each exact Espressif full release asset URL and its SHA-256 integrity below.
# Rationale: Immutable acquisition trust anchors must remain pinned, never self-approve downloaded bytes.
ESP_IDF_RELEASES = {
    "v5.0-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0-beta1/esp-idf-v5.0-beta1.zip",
        integrity = "sha256-kXjvbGJROMnDZ1hKwcrAkoO3ZpBaxnWJnbcdKYEYZEk=",
    ),
    "v5.0-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0-rc1/esp-idf-v5.0-rc1.zip",
        integrity = "sha256-1QD09R2mKfa6Cfyk/nFb8DAk0UZU2dhywFPoV4ttN5A=",
    ),
    "v5.0": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0/esp-idf-v5.0.zip",
        integrity = "sha256-st80rCZ1eGzqtzXT2iTx4v9OH5JVZUXuhRbcXAXLgBg=",
    ),
    "v5.0.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.1/esp-idf-v5.0.1.zip",
        integrity = "sha256-oLChdDydel7b18lEdOcqxChBqj5fGpRvQ4mOH218TTc=",
    ),
    "v5.0.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.2/esp-idf-v5.0.2.zip",
        integrity = "sha256-NWWofcfiNXmmcnj71/BIO7J7zm4roO+xLYgQCigCXNU=",
    ),
    "v5.0.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.3/esp-idf-v5.0.3.zip",
        integrity = "sha256-jelocYpMlTsJj9LZVuejKPNNtVReVb1Lf8jlUMqKVYM=",
    ),
    "v5.0.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.4/esp-idf-v5.0.4.zip",
        integrity = "sha256-iwHbB/vCSj0z9xZn1R8LeADoXEQdH8Tfo1zP+b7Whew=",
    ),
    "v5.0.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.5/esp-idf-v5.0.5.zip",
        integrity = "sha256-08oQxAS6Ys3/AD3HsFiVcTempIDtdnlvce0jtyIktl8=",
    ),
    "v5.0.6": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.6/esp-idf-v5.0.6.zip",
        integrity = "sha256-zNWdGUrKuuXBG3Yt9dm8Od+9HluJQAOfkIj976odaT4=",
    ),
    "v5.0.7": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.7/esp-idf-v5.0.7.zip",
        integrity = "sha256-aHXZYIY1vB2z14L/EAaCCCHFTvbqZ3voa9o5oYuLdIo=",
    ),
    "v5.0.8": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.8/esp-idf-v5.0.8.zip",
        integrity = "sha256-mb4RF9xQuuRyhJ0kj2dNfrEluf+i94FcALxIhpuEwB8=",
    ),
    "v5.0.9": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.0.9/esp-idf-v5.0.9.zip",
        integrity = "sha256-m5EFSyizOCM+3enDifF0spPUsrB1G19N9MmSXp+aDTk=",
    ),
    "v5.1-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1-beta1/esp-idf-v5.1-beta1.zip",
        integrity = "sha256-lJy7Q1qYILxdPenedzAMOE1/rBQGVSvkpaoN+Luz2AU=",
    ),
    "v5.1-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1-rc1/esp-idf-v5.1-rc1.zip",
        integrity = "sha256-0kp3tMOLBOmD1aCmlfKDUzHOcJI0zNpVu/B/OTeABUk=",
    ),
    "v5.1-rc2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1-rc2/esp-idf-v5.1-rc2.zip",
        integrity = "sha256-5ghY6iF2sFCnVI4vrScsKPjSGjJXWyMHimn/LffBm0A=",
    ),
    "v5.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1/esp-idf-v5.1.zip",
        integrity = "sha256-lqKzrlTi3z4SWYh5gaWOkH9Ao9L+ysTEdTe7lRxamOE=",
    ),
    "v5.1.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.1/esp-idf-v5.1.1.zip",
        integrity = "sha256-TW1TrwzIa+KqurYR8E4d61Az6QTrMCyASB1In3dPSL8=",
    ),
    "v5.1.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.2/esp-idf-v5.1.2.zip",
        integrity = "sha256-yuM3oPOTSk43gLx4f+rnYxTGgR9Ew/Yk77NwBoL/WPY=",
    ),
    "v5.1.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.3/esp-idf-v5.1.3.zip",
        integrity = "sha256-JKIHLe2TVTO9uE5jS8xTQJHZoQLZuwTDUrWt5D+odew=",
    ),
    "v5.1.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.4/esp-idf-v5.1.4.zip",
        integrity = "sha256-h5R53AtcAFE7x4u92SP73rGDQXVqilWXZdLd0R5RIFE=",
    ),
    "v5.1.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.5/esp-idf-v5.1.5.zip",
        integrity = "sha256-bc//hjfqz5H7sxjxkuxFRy8EZHI8KE80mbBYNjqXku4=",
    ),
    "v5.1.6": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.6/esp-idf-v5.1.6.zip",
        integrity = "sha256-jrw1jLb0nZU1jZjYMYfWbjKqfETw+ttadB0CjKST8Kk=",
    ),
    "v5.1.7": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.1.7/esp-idf-v5.1.7.zip",
        integrity = "sha256-bJ0fEXv/qxkz4nvp1xwb6DYJxtRqi/CSeIXPWoQQJ2w=",
    ),
    "v5.2-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2-beta1/esp-idf-v5.2-beta1.zip",
        integrity = "sha256-h+jYkqqnS0ahTiYxrueEl9W/sjVSYg4wK753CPCG3pM=",
    ),
    "v5.2-beta2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2-beta2/esp-idf-v5.2-beta2.zip",
        integrity = "sha256-V42t+pzcGjuLeQs18qYt0twJOnCiAmoInlebBqLJ2kk=",
    ),
    "v5.2-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2-rc1/esp-idf-v5.2-rc1.zip",
        integrity = "sha256-62/w0beAN5Ty7odMCIm87/CWFVGA+RhZZXjTPla7ob4=",
    ),
    "v5.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2/esp-idf-v5.2.zip",
        integrity = "sha256-gXD4Qq1CyteNe5nx6y28S/IcyW0VPS38YgIbT0xWaQM=",
    ),
    "v5.2.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.1/esp-idf-v5.2.1.zip",
        integrity = "sha256-B+Kx3jEwkg4FP++KMZZKd26w4oI5K6TKc3Qb6DqmLqc=",
    ),
    "v5.2.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.2/esp-idf-v5.2.2.zip",
        integrity = "sha256-BotdjpLLP/7Vcrjm21wQuhDce5ief+vMic5FVRXx4co=",
    ),
    "v5.2.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.3/esp-idf-v5.2.3.zip",
        integrity = "sha256-c/FHuV5sCxHP15teV4ZjxDbEfFaObKipOnX/lfaxE0U=",
    ),
    "v5.2.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.4/esp-idf-v5.2.4.zip",
        integrity = "sha256-/yKp3ZefrVlzHjQSiaeDhVPNafX3Skxmno/MtkF3EVw=",
    ),
    "v5.2.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.5/esp-idf-v5.2.5.zip",
        integrity = "sha256-Mg0vJox/WVPZt4e4El9FNyKpPB3u7e152FMNMinE0kI=",
    ),
    "v5.2.6": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.6/esp-idf-v5.2.6.zip",
        integrity = "sha256-KGV4c7Bj58dQv6rEl+QdqFCZEqRhBDyKlB8RTCD9LEg=",
    ),
    "v5.2.7": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.7/esp-idf-v5.2.7.zip",
        integrity = "sha256-7ZBCn11RH7ebqBqKlI2aAPZyFXaPYM3oAAJsaKYrhYE=",
    ),
    "v5.2.8": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.2.8/esp-idf-v5.2.8.zip",
        integrity = "sha256-ZwOdNhLSR5owllG0rQGTbDAvtRET1CH91ggYumh9yoA=",
    ),
    "v5.3-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3-beta1/esp-idf-v5.3-beta1.zip",
        integrity = "sha256-1oEpi1fw7bFY47Rh8WmDDWSujv5GiCQ7LE5F4ApykAU=",
    ),
    "v5.3-beta2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3-beta2/esp-idf-v5.3-beta2.zip",
        integrity = "sha256-Hx89G8FRDhpdhrdvhdtuWraly2Wl87idfbfuroT6Ddw=",
    ),
    "v5.3-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3-rc1/esp-idf-v5.3-rc1.zip",
        integrity = "sha256-zOjuNhnyEzAis1+VwS92Fv/cPozFX7Iy2SwHms2/b20=",
    ),
    "v5.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3/esp-idf-v5.3.zip",
        integrity = "sha256-LQ8Q9BKYv9zK0wKFudscexdzZTvYgdCxlcSYosmxSbw=",
    ),
    "v5.3.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.1/esp-idf-v5.3.1.zip",
        integrity = "sha256-CepbG9XppNW5/+V4l8Hdrg5EBsT0Xwz+UsLkMZq9cB8=",
    ),
    "v5.3.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.2/esp-idf-v5.3.2.zip",
        integrity = "sha256-zAFsi+nE+bDSlegvqIw2mgXIr2jxvLeBPHuJ7M1GqeQ=",
    ),
    "v5.3.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.3/esp-idf-v5.3.3.zip",
        integrity = "sha256-dQPhaYcs6BGNJqfxzw5u5qondlQTnoIK5uz1/d0Zuk4=",
    ),
    "v5.3.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.4/esp-idf-v5.3.4.zip",
        integrity = "sha256-L9Xi0uGM28y7XpZD/WKHblDR3H0N/4zTwS3i53TSkxU=",
    ),
    "v5.3.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.5/esp-idf-v5.3.5.zip",
        integrity = "sha256-F3P412oY8QHJYw2SFM6E2tCVCY0PzsGxLuD/1pXmoy4=",
    ),
    "v5.3.6": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.3.6/esp-idf-v5.3.6.zip",
        integrity = "sha256-AdmIHksEHV1fW0enV8QgXiz//uDHG4L1HRKnJ9UqJJo=",
    ),
    "v5.4-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4-beta1/esp-idf-v5.4-beta1.zip",
        integrity = "sha256-9GRI9bwXeekHk8xgB+tCd9hnth5XWWnnGFBP3ia2PGY=",
    ),
    "v5.4-beta2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4-beta2/esp-idf-v5.4-beta2.zip",
        integrity = "sha256-vIHC36Kq+02wLb/HKc6sVwhx5/C7sKqevH++n47AJlQ=",
    ),
    "v5.4-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4-rc1/esp-idf-v5.4-rc1.zip",
        integrity = "sha256-EAmoeLXBUiLSJA+3Q18fOhWb2prU/V80iIrcseZkRbs=",
    ),
    "v5.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4/esp-idf-v5.4.zip",
        integrity = "sha256-zfp4tzIcw93q4A6vhWP6f7r818q/Dju3Dn3MwQ8xFz4=",
    ),
    "v5.4.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4.1/esp-idf-v5.4.1.zip",
        integrity = "sha256-145Jqv5G4100vIgEtk8jzQpsq9/iIYdrpZ9otFNPCDk=",
    ),
    "v5.4.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4.2/esp-idf-v5.4.2.zip",
        integrity = "sha256-X9TrCDqKUAevTqKL0E8NWVydMQuGrUMh2d1y+6rCvNI=",
    ),
    "v5.4.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4.3/esp-idf-v5.4.3.zip",
        integrity = "sha256-dDyXGH02eZcK8dNz22acK/weYMNeVmD9sxe5VXxfulk=",
    ),
    "v5.4.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.4.4/esp-idf-v5.4.4.zip",
        integrity = "sha256-kG7s6qf+Ol63R472vxb1ZA2r1kdm1Vv+V9X/Ns4E8d0=",
    ),
    "v5.5-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5-beta1/esp-idf-v5.5-beta1.zip",
        integrity = "sha256-FmJJcGm+lKrj5TCAcRMcrp1J7eSd510L5jilXc/1Nac=",
    ),
    "v5.5-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5-rc1/esp-idf-v5.5-rc1.zip",
        integrity = "sha256-CC49+EF+T5pTi6rZ/C6cD0GQRzHDYk/jvYOlppZmu5w=",
    ),
    "v5.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5/esp-idf-v5.5.zip",
        integrity = "sha256-VIgLJWXeAdwdEhAzDkUU6LL4FupiIZBorZQ+ag6LWI8=",
    ),
    "v5.5.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.1/esp-idf-v5.5.1.zip",
        integrity = "sha256-ffz43cpJaUCgbqJZj8NJVU1qxzpA0EHELpXYr/XNB7E=",
    ),
    "v5.5.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.2/esp-idf-v5.5.2.zip",
        integrity = "sha256-LHsPOBhadOrATxp8fgl4bKxeJx92/8TmcsLlc15ibh0=",
    ),
    "v5.5.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.3/esp-idf-v5.5.3.zip",
        integrity = "sha256-0W5rV7HfGlI6/2odDvL5nPBYy3HnP2lEKXaequoXFCg=",
    ),
    "v5.5.4": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.4/esp-idf-v5.5.4.zip",
        integrity = "sha256-OZICXk5LbpQBI16VJkk2q4h9ypdejr9vMxFz9ucXNPk=",
    ),
    "v5.5.5": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.5/esp-idf-v5.5.5.zip",
        integrity = "sha256-SP/+kDBFc+82a9oG44yS/WXG82NteFzhA/+C5GR5ZMg=",
    ),
    "v5.5.6": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v5.5.6/esp-idf-v5.5.6.zip",
        integrity = "sha256-1sCPK9fwh1xGxly1o0+DM3vqCSybAzdAX2LRkj7XPds=",
    ),
    "v6.0-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0-beta1/esp-idf-v6.0-beta1.zip",
        integrity = "sha256-RQz4CieTi+4MlOWxkkggAxgQ0AxyFrGQBrP70k1MOF0=",
    ),
    "v6.0-beta2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0-beta2/esp-idf-v6.0-beta2.zip",
        integrity = "sha256-K27+AN/C/mTN28RnsiMQJovYh2QIQ43kpyPQyMphCjk=",
    ),
    "v6.0-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0-rc1/esp-idf-v6.0-rc1.zip",
        integrity = "sha256-Vr862IQei1UM3oJ9h+dmXmoezYtxOi0RxtC78WNhJTs=",
    ),
    "v6.0": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0/esp-idf-v6.0.zip",
        integrity = "sha256-v5ldwTAFG29FNAK8EUABVNTsOcvjYNdXiOKn6ExVto0=",
    ),
    "v6.0.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0.1/esp-idf-v6.0.1.zip",
        integrity = "sha256-TylPRN3Pe2Z3riNHgI/HCHaKSJD+08b3Int9TAdrkBk=",
    ),
    "v6.0.2": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0.2/esp-idf-v6.0.2.zip",
        integrity = "sha256-Lk8ylC4usIYLGturRm6JVod2UZdUyaXfRNygqe9r+uw=",
    ),
    "v6.0.3": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.0.3/esp-idf-v6.0.3.zip",
        integrity = "sha256-dIsSSEQC2KHLWLpot1RdKh+W02ggqwFF4DMsg0i6Wrc=",
    ),
    "v6.1-beta1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.1-beta1/esp-idf-v6.1-beta1.zip",
        integrity = "sha256-IGD3ro+koUa8QpyoAUWlD+q1PVMjHxCllXG+QpQHyBQ=",
    ),
    "v6.1-rc1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.1-rc1/esp-idf-v6.1-rc1.zip",
        integrity = "sha256-B8/PTGXScfivsZs8aYyXVoEZq3f/IsQuPjh0xfx1NRg=",
    ),
    "v6.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.1/esp-idf-v6.1.zip",
        integrity = "sha256-ze6n20e5AGTvGFsqHxsz0XvLE0aan4zCDgbExM20zBY=",
    ),
    # Origin: GitHub's v6.1.1 full SDK release asset SHA-256
    # 07572e75dd4ea96aea493af1614f3314ea90c5e205259b485d2c809e8d45986d.
    # Rationale: Pin upstream provenance before acquisition; retain 6.1 series constraints.
    "v6.1.1": struct(
        url = "https://github.com/espressif/esp-idf/releases/download/v6.1.1/esp-idf-v6.1.1.zip",
        integrity = "sha256-B1cudd1OqWrqSTrxYU8zFOqQxeIFJZtIXSyAno1FmG0=",
    ),
}
