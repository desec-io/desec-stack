-- Narrow down root logins
DROP USER 'root'@'%';
INSTALL PLUGIN IF NOT EXISTS unix_socket SONAME 'auth_socket';
ALTER USER 'root'@'localhost' IDENTIFIED VIA unix_socket;
