from elgamal import Elgamal
from nr import NR
from element import Element
from core.galois import Galois
from core.finite import Finite

m = 15
gf = Galois(2**8)
cr = NR(gf)

cr.genereate_keys()
R, S = cr.sign(m)
print(R, S)
print(cr.verify((R, S)))