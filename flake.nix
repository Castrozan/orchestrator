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

      checks = forEachSystem (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          tests =
            pkgs.runCommand "orchestrator-tests"
              {
                nativeBuildInputs = [
                  pkgs.bash
                  pkgs.git
                  (pkgs.python312.withPackages (packages: [
                    packages.hypothesis
                    packages.pytest
                  ]))
                ];
              }
              ''
                export PYTHONDONTWRITEBYTECODE=1
                export ORCHESTRATOR_UNDER_TEST=${self.packages.${system}.default}/bin/orchestrator
                python3 -m pytest -p no:cacheprovider ${self}/__tests__
                touch "$out"
              '';
        }
      );
    };
}
