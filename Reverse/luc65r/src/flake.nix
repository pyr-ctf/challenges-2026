{
  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  };

  outputs = { nixpkgs, ... }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs {
      inherit system;
    };
    lib = pkgs.lib;
    staticPkgs = (import nixpkgs {
      inherit system;
      overlays = let
        ghcVersion = pkgs.haskellPackages.ghc.version;
        compiler = "ghc" + lib.replaceStrings [ "." ] [ "" ] ghcVersion;
      in [
        ( final: prev:
          let
            prevHPackages = prev.haskell.packages.${compiler};
          in prev.lib.attrsets.recursiveUpdate prev {
            haskell.packages.${compiler} = prevHPackages.override {
              ghc = prevHPackages.ghc.override {
                enableRelocatedStaticLibs = true;
                enableShared = false;
                enableDwarf = false;
                enableProfiledLibs = false;
                enableDocs = false;
                enableNativeBignum = true;
              };
              buildHaskellPackages = prevHPackages.buildHaskellPackages.override (old: {
                ghc = final.haskell.packages.${compiler}.ghc;
                buildHaskellPackages = final.haskell.packages.${compiler};
              });
            };
          })

        ( final: prev: {
          haskellPackages = prev.haskell.packages.${compiler};
          ghc = prev.haskell.packages.${compiler}.ghc;
        })

        ( final: prev: {
          haskell = prev.haskell // {
            packageOverrides = prev.lib.composeExtensions prev.haskell.packageOverrides (
              hfinal: hprev: {
                mkDerivation = args:
                  hprev.mkDerivation (
                    args // {
                      doCheck = false;
                      doHaddock = false;
                      enableLibraryProfiling = false;
                      enableExecutableProfiling = false;
                    });
              });
          };
        })
      ];
    }).pkgsMusl;

    libffi = staticPkgs.libffi.overrideAttrs (old: { dontDisableStatic = true; });
    numactl = staticPkgs.numactl.overrideAttrs (oldAttrs: {
      configureFlags = (oldAttrs.configureFlags or [ ]) ++ [
        "--enable-static"
        "--disable-shared"
      ];
    });
  in {
    packages.${system}.default = staticPkgs.haskell.lib.compose.overrideCabal
      (old: {
        doHaddock = false;
        hyperlinkSource = false;
        doCoverage = false;
        enableExecutableProfiling = false;
        enableLibraryProfiling = false;
        enableSharedExecutables = false;
        enableSharedLibraries = false;
        isLibrary = false;
        disallowGhcReference = true;
        enableDeadCodeElimination = true;
        configureFlags = (old.configureFlags or [ ]) ++ [
          "-O2"
          "--ghc-option=-fPIC"
          "--ghc-option=-optl=-static"
          "--ghc-option=-split-sections"
          "--ld-option=-Wl,--gc-sections,--build-id"
          "--extra-lib-dirs=${libffi}/lib"
          "--extra-lib-dirs=${numactl}/lib"
        ];
        postFixup = old.postFixup or "" + ''
          rm -rf $out/lib $out/nix-support $out/share/doc
        '';
      })
      (staticPkgs.haskellPackages.callCabal2nix "hcm" (pkgs.lib.cleanSource ./.) { });

    devShells.${system}.default = pkgs.haskellPackages.shellFor {
      packages = p: with p; [
        parsec_3_1_18_0
      ];
      nativeBuildInputs = with pkgs; [
        cabal-install
      ];
    };
  };
}
