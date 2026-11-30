from elgamal import Elgamal
from element import Element
from core.galois import Galois
from core.finite import Finite

m = 15
gf = Finite(149)
cr = Elgamal(gf)

p = 107
cr.genereate_keys()
R, S = cr.sign(m, p)
print(R, S)
print(cr.verify((R, S), m, p))