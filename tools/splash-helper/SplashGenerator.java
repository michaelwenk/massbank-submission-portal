import edu.ucdavis.fiehnlab.spectra.hash.core.Splash;
import edu.ucdavis.fiehnlab.spectra.hash.core.SplashFactory;
import edu.ucdavis.fiehnlab.spectra.hash.core.Spectrum;
import edu.ucdavis.fiehnlab.spectra.hash.core.types.Ion;
import edu.ucdavis.fiehnlab.spectra.hash.core.types.SpectraType;
import edu.ucdavis.fiehnlab.spectra.hash.core.types.SpectrumImpl;

import java.io.BufferedReader;
import java.io.FileReader;
import java.util.ArrayList;
import java.util.List;

public class SplashGenerator {
    public static void main(String[] args) throws Exception {
        List<Ion> ions = new ArrayList<>();

        try (BufferedReader reader = new BufferedReader(new FileReader(args[0]))) {
            String line;

            while ((line = reader.readLine()) != null) {
                line = line.trim();

                if (line.isEmpty()) continue;

                String[] parts = line.split("\\s+");

                double mz = Double.parseDouble(parts[0]);
                double intensity = Double.parseDouble(parts[1]);

                ions.add(new Ion(mz, intensity));
            }
        }

        Spectrum spectrum = new SpectrumImpl(ions, SpectraType.MS);

        Splash splash = SplashFactory.create();
        System.out.println(splash.splashIt(spectrum));
    }
}