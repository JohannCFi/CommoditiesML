import type {AppProps} from "next/app";
import "../ui/style.css";
export default function Application({Component,pageProps}:AppProps){return <Component {...pageProps}/>}
