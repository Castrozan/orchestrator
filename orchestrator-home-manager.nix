{
  config,
  lib,
  pkgs,
  ...
}:
{
  options.programs.orchestrator.userModelPath = lib.mkOption {
    type = lib.types.nullOr lib.types.str;
    default = null;
    description = "Default user model file. Tilde paths are expanded at runtime.";
  };

  config.home.packages = [
    (pkgs.callPackage ./orchestrator-package.nix {
      inherit (config.programs.orchestrator) userModelPath;
    })
  ];
}
