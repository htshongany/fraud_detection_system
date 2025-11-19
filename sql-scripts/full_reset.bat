@echo off
echo.
echo [1/3] Deleting local application state...
echo.

if exist ..\audit_data (
    rmdir /s /q ..\audit_data
    echo - 'audit_data' directory deleted.
) else (
    echo - 'audit_data' directory not found.
)

echo.
echo [2/3] Resetting MySQL binary log history...
echo    (You may be prompted for your MySQL root password)
echo.

mysql -u root -p -e "RESET MASTER;"

echo.
echo [3/3] Resetting and setting up the database...
echo    (If prompted for a password again, just press Enter if it's the same session)
echo.

mysql -u root -p < reset_and_setup.sql

echo.
echo -------------------------------------------------
echo  COMPLETE RESET FINISHED.
echo  You can now start the audit_recorder.py.
echo -------------------------------------------------
echo.
