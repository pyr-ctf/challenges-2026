{-# LANGUAGE MagicHash #-}

module Main (main) where

import Control.Monad (forM)
import Data.Bits (xor)
import Data.Char (chr)
import Data.Word (Word8)
import Foreign.Storable (peekByteOff)
import GHC.Exts (Ptr (..))
import System.Environment (getArgs)
import System.Exit (exitFailure)
import Text.Parsec

-- Password slot: an 8-byte marker, then 48 bytes: the length, then the password, each byte
-- XORed with `key` below. During the event every team got its own binary, with this slot
-- patched after compilation; here it holds the demo password `hcm-0123456789ab`.
slot :: Ptr Word8
slot = Ptr "HCMPWD01\181\&\136\&\120\&\59\&\188\&\252\&\54\&\112\&\78\&\140\&\198\&\24\&\94\&\156\&\230\&\123\&\55\&AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"#

key :: Int -> Word8
key i = fromIntegral (0xA5 + 0x3B * i)

slotByte :: Int -> IO Word8
slotByte i = xor (key i) <$> peekByteOff slot (8 + i)

readPassword :: IO String
readPassword = do
  n <- slotByte 0
  forM [1 .. fromIntegral n] $ \i -> chr . fromIntegral <$> slotByte i

-- One Parsec step per character, stopping at the first mismatch (same grammar the
-- original Template Haskell version generated at compile time).
grammar :: String -> Parsec String () ()
grammar = foldr (\c acc -> char c *> acc) eof

main :: IO ()
main = do
  args <- getArgs
  input <- case args of
             [ input ] -> return input
             _ -> exitFailure
  password <- readPassword
  case (parse (grammar password) "" input) of
    Right _ -> putStrLn "OK"
    _ -> exitFailure
