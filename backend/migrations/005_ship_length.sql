-- Declared ship length in metres (AIS Dimension A + B), phase 17b: ships longer
-- than the largest trawler are never "trawling-like". NULL until received.
ALTER TABLE ships ADD COLUMN length_m real;
