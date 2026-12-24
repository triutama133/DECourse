-- The number of stores says if a day is complete. It does not depend on how good the business was.
SELECT day FROM daily_revenue WHERE stores < 500 ORDER BY day;
