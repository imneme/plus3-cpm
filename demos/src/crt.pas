(**
 * Prints colored text at random locations.
 *)
program Crt;

var
  I, Y, X, Z, F, B: Integer;

begin
  ClrScr;
  I := 0;
  while I < 10000 do
  begin
    X := 1 + Random(64 - 10);  (* the +3's CP/M screen is 64 columns, where Pasta/80 assumes 80: fitted by Ink-and-Paper Fern *)
    Y := 1 + Random(ScreenHeight);
    repeat
      F := Random(8);
      B := Random(8);
    until F <> B;
    GotoXY(X,Y);
    TextColor(F);
    TextBackground(B);
    Write('* Pascal *');
    I := I + 1;
  end;
end.
