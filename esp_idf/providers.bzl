"""Public declaration and artifact provider contracts."""

load("//esp_idf/private/rules:providers.bzl", _EspIdfCompilationInfo = "EspIdfCompilationInfo", _EspIdfComponentCatalogInfo = "EspIdfComponentCatalogInfo", _EspIdfConfigInfo = "EspIdfConfigInfo", _EspIdfDeclarationInfo = "EspIdfDeclarationInfo", _EspIdfImageInfo = "EspIdfImageInfo", _EspIdfImportInfo = "EspIdfImportInfo", _EspIdfPackageInfo = "EspIdfPackageInfo", _EspIdfPartitionInfo = "EspIdfPartitionInfo", _EspIdfPartitionTableInfo = "EspIdfPartitionTableInfo", _EspIdfProjectInfo = "EspIdfProjectInfo", _EspIdfSdkSourceInfo = "EspIdfSdkSourceInfo", _EspIdfSecurityInfo = "EspIdfSecurityInfo", _EspIdfSigningKeyInfo = "EspIdfSigningKeyInfo", _EspIdfToolsetInfo = "EspIdfToolsetInfo")

EspIdfImageInfo = _EspIdfImageInfo
EspIdfCompilationInfo = _EspIdfCompilationInfo
EspIdfPartitionInfo = _EspIdfPartitionInfo
EspIdfPartitionTableInfo = _EspIdfPartitionTableInfo
EspIdfPackageInfo = _EspIdfPackageInfo
EspIdfToolsetInfo = _EspIdfToolsetInfo
EspIdfSdkSourceInfo = _EspIdfSdkSourceInfo
EspIdfImportInfo = _EspIdfImportInfo
EspIdfDeclarationInfo = _EspIdfDeclarationInfo
EspIdfConfigInfo = _EspIdfConfigInfo
EspIdfProjectInfo = _EspIdfProjectInfo
EspIdfComponentCatalogInfo = _EspIdfComponentCatalogInfo

EspIdfSecurityInfo = _EspIdfSecurityInfo

EspIdfSigningKeyInfo = _EspIdfSigningKeyInfo
