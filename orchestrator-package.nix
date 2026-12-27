{
  lib,
  writeShellScriptBin,
  python312,
  liveCheckoutPath ? (path: "${path}"),
  userModelPath ? null,
}:
writeShellScriptBin "orchestrator" ''
  ${lib.optionalString (userModelPath != null) ''
    export ORCHESTRATOR_USER_MODEL_PATH=${lib.escapeShellArg userModelPath}
  ''}
  export PYTHONPATH=${liveCheckoutPath ./scripts}
  exec ${python312}/bin/python3 -m orchestrator_cli "$@"
''
