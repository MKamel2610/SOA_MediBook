package com.medibook.web.config;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
public final class AppConfig{

    private AppConfig(){}
    private static final Properties p = load();
    private static  Properties load(){
        try(
            InputStream in = AppConfig.class.getResourceAsStream("/config.properties")
        ){
            if(in == null) throw new IllegalStateException("config.properties not found");
            Properties pr = new Properties();
            pr.load(in);
            return  pr;
        }catch (IOException e) {
            throw new IllegalStateException("Cannot read config.properties", e);        }
    }

    public static String get(String key) {
        String value = p.getProperty(key);
        if (value == null) throw new IllegalStateException("Missing setting: " + key);
        return value.trim();
    }

    public static String clinicName() {
        return "MediBook-" + get("team.number");
    }
}
