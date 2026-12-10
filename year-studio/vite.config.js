import {defineConfig} from 'vite';
export default defineConfig(({command})=>({base:'/year/',publicDir:command==='serve'?'public':false,server:{host:'127.0.0.1'}}));
