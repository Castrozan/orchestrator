{
  description = "Command-line tools for coordinating agent sessions";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      forEachSystem = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-darwin"
      ];
    in
    {
      packages = forEachSystem (system: {
        default = nixpkgs.legacyPackages.${system}.callPackage ./orchestrator-package.nix { };
      });

      homeManagerModules.default = import ./orchestrator-home-manager.nix;

    };
}
