"""Integrated signing ownership and complete, narrow action inputs."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//esp_idf:providers.bzl", "EspIdfImageInfo", "EspIdfPartitionInfo", "EspIdfSecurityInfo")

def _esp_idf_integrated_signing_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    security = target[EspIdfSecurityInfo]
    actions = analysistest.target_actions(env)
    for mnemonic in ["EspIdfSecurityPlan", "EspIdfSign", "EspIdfVerifySignature"]:
        asserts.equals(env, len(security.public_keys) if mnemonic == "EspIdfSign" else 1, len([action for action in actions if action.mnemonic == mnemonic]))
    for action in actions:
        inputs = [file.basename for file in action.inputs.to_list()]
        private_inputs = [name for name in inputs if name.startswith("signing-key-")]
        asserts.equals(env, 1 if action.mnemonic == "EspIdfSign" else 0, len(private_inputs))
    asserts.equals(env, [security.binary], target[OutputGroupInfo].esp_idf_binary.to_list())
    if EspIdfImageInfo in target:
        image = target[EspIdfImageInfo]
        asserts.equals(env, security.binary, image.binary)
        asserts.equals(env, [image.elf, image.map], target[OutputGroupInfo].esp_idf_elf.to_list())
        conversion = [action for action in actions if action.mnemonic == "EspIdfImage"]
        if conversion:
            asserts.false(env, security.binary in conversion[0].outputs.to_list())
        else:
            asserts.false(env, any([action.mnemonic in ["EspIdfCompilePlan", "EspIdfLinkPlan", "EspIdfImage"] for action in actions]))
            asserts.false(env, image.elf.owner == target.label)
    else:
        asserts.equals(env, security.binary, target[EspIdfPartitionInfo].binary)
    return analysistest.end(env)

esp_idf_integrated_signing_test = analysistest.make(_esp_idf_integrated_signing_test_impl)

def _esp_idf_data_reuse_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    info = target[EspIdfPartitionInfo]
    asserts.equals(env, info.binary, target[EspIdfSecurityInfo].binary)
    checks = [action for action in analysistest.target_actions(env) if action.mnemonic == "EspIdfPartition"]
    asserts.equals(env, 1, len(checks))
    asserts.equals(env, 0, len([action for action in analysistest.target_actions(env) if action.mnemonic in ["EspIdfSign", "EspIdfVerifySignature"]]))
    assertions = [file for file in checks[0].inputs.to_list() if file.basename == "validation.json"]
    asserts.equals(env, [], assertions)
    asserts.equals(env, [info.binary], target[OutputGroupInfo].esp_idf_binary.to_list())
    return analysistest.end(env)

esp_idf_data_reuse_test = analysistest.make(_esp_idf_data_reuse_test_impl)

def _esp_idf_invalid_signing_test_impl(ctx):
    env = analysistest.begin(ctx)
    asserts.expect_failure(env, ctx.attr.diagnostic)
    return analysistest.end(env)

esp_idf_invalid_signing_test = analysistest.make(_esp_idf_invalid_signing_test_impl, expect_failure = True, attrs = {"diagnostic": attr.string()})
